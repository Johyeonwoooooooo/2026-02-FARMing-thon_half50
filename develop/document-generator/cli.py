"""Command line interface for the Korean PDF application form filler."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

try:
    from .pdfFiller import (
        fillDocumentPdf,
        listSupportedForms,
        renderPdfPreviewImages,
    )
    from .fieldMaps import getFormSpec
except ImportError:
    from pdfFiller import (
        fillDocumentPdf,
        listSupportedForms,
        renderPdfPreviewImages,
    )
    from fieldMaps import getFormSpec


formTypeChoices = ["welfareEquipment", "integratedCare", "longtermCare"]


def reconfigureStdio():
    """Force UTF-8 encoded standard streams on Windows when supported."""
    if os.name != "nt":
        return
    for streamName in ("stdout", "stderr"):
        stream = getattr(sys, streamName, None)
        if stream is None:
            continue
        reconfigure = getattr(stream, "reconfigure", None)
        if not callable(reconfigure):
            continue
        try:
            reconfigure(encoding="utf-8")
        except (ValueError, OSError):
            pass


def buildArgumentParser():
    """Create the argparse parser used by the CLI entry point."""
    parser = argparse.ArgumentParser(
        prog="pdfFiller",
        description="Fill Korean welfare / care application PDFs from a JSON payload.",
    )
    parser.add_argument(
        "--form",
        choices=formTypeChoices,
        default=None,
        help="Target form type to fill.",
    )
    parser.add_argument(
        "--input-json",
        dest="inputJson",
        default=None,
        help="Path to the UTF-8 encoded JSON payload file.",
    )
    parser.add_argument(
        "--output",
        default=None,
        help="Path of the generated PDF file.",
    )
    parser.add_argument(
        "--render-preview",
        dest="renderPreview",
        default=None,
        help="Optional directory to save 150 DPI PNG previews of target pages.",
    )
    parser.add_argument(
        "--dpi",
        type=int,
        default=150,
        help="Resolution used when rendering preview images (default: 150).",
    )
    parser.add_argument(
        "--font-path",
        dest="fontPath",
        default=None,
        help="Optional override for the Korean font file.",
    )
    parser.add_argument(
        "--list-forms",
        dest="listForms",
        action="store_true",
        help="Print the supported form list as JSON and exit.",
    )
    return parser


def emitJson(payload, stream=None):
    """Print a payload as UTF-8 JSON."""
    stream = stream if stream is not None else sys.stdout
    print(json.dumps(payload, ensure_ascii=False, indent=2), file=stream)


def loadPayload(inputPath):
    """Read and decode the UTF-8 JSON payload file."""
    with Path(inputPath).open("r", encoding="utf-8") as fileHandle:
        return json.load(fileHandle)


def resolvePdfBytesSize(pdfResult, outputPath):
    """Determine the byte size of the produced PDF."""
    if isinstance(pdfResult, (bytes, bytearray)):
        return len(pdfResult)
    outputFile = Path(outputPath)
    if outputFile.exists():
        return outputFile.stat().st_size
    return 0


def renderPreviewsIfRequested(args, formSpec, outputPath):
    from pathlib import Path

    if not args.renderPreview:
        return []

    previewDirectory = Path(args.renderPreview)
    previewDirectory.mkdir(parents=True, exist_ok=True)

    targetPages = list(getattr(formSpec, "targetPages", None) or []) or None

    previewPaths = renderPdfPreviewImages(
        pdfSource=str(outputPath),
        outputDir=str(previewDirectory),
        prefix=args.form,
        dpi=args.dpi,
        pageIndices=targetPages,
    )

    return [str(imagePath) for imagePath in previewPaths or []]


def main(argv=None):
    """Run the CLI and return a process exit code."""
    reconfigureStdio()
    parser = buildArgumentParser()
    args = parser.parse_args(argv)

    if args.listForms:
        emitJson(listSupportedForms())
        return 0

    missingFlags = []
    if not args.form:
        missingFlags.append("--form")
    if not args.inputJson:
        missingFlags.append("--input-json")
    if not args.output:
        missingFlags.append("--output")
    if missingFlags:
        parser.error("missing required arguments: " + ", ".join(missingFlags))

    outputPath = Path(args.output)

    try:
        payloadData = loadPayload(args.inputJson)
    except (OSError, ValueError) as error:
        emitJson({"error": f"failed to read input JSON: {error}"}, stream=sys.stderr)
        return 1

    try:
        formSpec = getFormSpec(args.form)
    except (KeyError, ValueError) as error:
        emitJson({"error": f"unknown form type '{args.form}': {error}"}, stream=sys.stderr)
        return 1

    try:
        pdfResult = fillDocumentPdf(
            formType=args.form,
            payload=payloadData,
            outputPath=str(outputPath),
            fontPath=args.fontPath,
        )
    except Exception as error:  # noqa: BLE001 - surfaced to the user as JSON
        emitJson({"error": f"failed to generate PDF: {error}"}, stream=sys.stderr)
        return 1

    try:
        previewImages = renderPreviewsIfRequested(args, formSpec, outputPath)
    except Exception as error:  # noqa: BLE001 - surfaced to the user as JSON
        emitJson({"error": f"failed to render preview images: {error}"}, stream=sys.stderr)
        return 1

    summary = {
        "formType": args.form,
        "outputPath": str(outputPath),
        "pdfBytesSize": resolvePdfBytesSize(pdfResult, outputPath),
        "previewImages": previewImages,
    }
    emitJson(summary)
    return 0


if __name__ == "__main__":
    sys.exit(main())
