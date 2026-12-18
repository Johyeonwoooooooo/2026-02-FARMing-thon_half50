import { useState } from 'react';
import { Printer, Download, X } from 'lucide-react';
import { InfoCard } from '../components/ui/index.js';
import { downloadApplicationDocument, printApplicationDocument } from '../services/welfareApi';
export default function DocumentPreview({ activeDoc, onClose }) {
  const documents =
    Array.isArray(activeDoc?.documents) && activeDoc.documents.length > 0
      ? activeDoc.documents
      : activeDoc
        ? [activeDoc]
        : [];

  const [selectedIndex, setSelectedIndex] = useState(0);

  const hasMultiple = documents.length > 1;
  const safeIndex = Math.min(Math.max(selectedIndex, 0), Math.max(documents.length - 1, 0));
  const current = documents[safeIndex] || null;
  const title = current?.benefitTitle || activeDoc?.benefitTitle || '신청서';

  const handlePrev = () => setSelectedIndex((index) => Math.max(index - 1, 0));
  const handleNext = () => setSelectedIndex((index) => Math.min(index + 1, documents.length - 1));

  return (
    <div className="fixed inset-0 z-50 bg-black/60 flex items-center justify-center p-4 anim-backdrop">
      <div className="bg-[#FFFFFF] rounded-[20px] p-5 max-h-[85%] overflow-y-auto w-full max-w-[520px] text-left anim-sheet-up">
        <div className="flex items-center justify-between gap-3">
          <h3 className="text-[20px] font-bold text-[#191F28]">{title}</h3>
          <button
            type="button"
            onClick={onClose}
            className="w-[44px] h-[44px] rounded-full bg-[#F2F4F6] active:bg-[#E8F3FF] flex items-center justify-center text-[#4E5968] btn-press-calm"
            aria-label="닫기"
          >
            <X size={22} />
          </button>
        </div>

        {hasMultiple && (
          <div className="flex justify-between items-center gap-2 my-3">
            <button
              type="button"
              className="btn-press-calm bg-[#F2F4F6] min-h-[56px] rounded-[16px] text-[18px] px-4 disabled:opacity-40"
              onClick={handlePrev}
              disabled={safeIndex === 0}
            >
              이전
            </button>
            <span className="text-[18px]">
              {safeIndex + 1} / {documents.length}
            </span>
            <button
              type="button"
              className="btn-press-calm bg-[#F2F4F6] min-h-[56px] rounded-[16px] text-[18px] px-4 disabled:opacity-40"
              onClick={handleNext}
              disabled={safeIndex === documents.length - 1}
            >
              다음
            </button>
          </div>
        )}

        {current?.pdfUrl ? (
          <iframe
            title="신청서 PDF"
            src={current.pdfUrl}
            className="w-full h-[36vh] rounded-[16px] border border-[#191F28]/10 bg-white"
          />
        ) : (
          <InfoCard
            title="신청서를 준비하고 있어요"
            summary="잠시 후 다시 확인해 주세요. 문제가 계속되면 처음부터 다시 시도해 주세요."
          />
        )}
        <div className="mt-5 flex gap-2">
          <button
            type="button"
            onClick={() => printApplicationDocument(current)}
            className="flex-1 min-h-[56px] rounded-[16px] bg-[#F2F4F6] active:bg-[#E8F3FF] text-[#191F28] text-[17px] font-bold flex items-center justify-center gap-2 btn-press-calm"
          >
            <Printer size={20} />
            인쇄
          </button>
          <button
            type="button"
            onClick={() =>
              downloadApplicationDocument({
                ...current,
                fileName: 'application-' + (safeIndex + 1),
              })
            }
            className="flex-1 min-h-[56px] rounded-[16px] bg-[#F2F4F6] active:bg-[#E8F3FF] text-[#191F28] text-[17px] font-bold flex items-center justify-center gap-2 btn-press-calm"
          >
            <Download size={20} />
            저장
          </button>
          <button
            type="button"
            onClick={onClose}
            className="flex-1 min-h-[56px] rounded-[16px] bg-[#3182F6] active:bg-[#1B64DA] text-[#FFFFFF] text-[17px] font-bold flex items-center justify-center btn-press-calm"
          >
            닫기
          </button>
        </div>
      </div>
    </div>
  );
}
