from dataclasses import dataclass

@dataclass
class TextFieldSpec:
    pageIndex: int
    rect: tuple[float, float, float, float]
    maxFontSize: float = 10.0
    align: int = 0

@dataclass
class MarkFieldSpec:
    pageIndex: int
    rect: tuple[float, float, float, float]

@dataclass
class FormSpec:
    formType: str
    displayName: str
    templateFile: str
    targetPages: tuple[int, ...]
    textFields: dict[str, TextFieldSpec]
    checkboxes: dict[str, dict[str, MarkFieldSpec]]
    circleMarks: dict[str, dict[str, MarkFieldSpec]]
    signatureFields: dict[str, MarkFieldSpec]

formSpecs: dict[str, FormSpec] = {
    "welfareEquipment": FormSpec(
        formType="welfareEquipment",
        displayName="복지용구 추가급여신청서",
        templateFile="welfare_equipment_form.pdf",
        targetPages=(0,),
        textFields={
            "applicantName": TextFieldSpec(0, (200.0, 133.5, 355.0, 149.5), 10.0, 0),
            "applicantBirthDate": TextFieldSpec(0, (442.0, 133.5, 536.0, 149.5), 9.5, 0),
            "applicantAddress": TextFieldSpec(0, (200.0, 151.3, 355.0, 167.5), 9.0, 0),
            "applicantActualAddress": TextFieldSpec(0, (200.0, 168.8, 355.0, 185.0), 9.0, 0),
            "applicantPhone": TextFieldSpec(0, (442.0, 155.0, 536.0, 182.0), 9.5, 0),
            "applicantLongtermCareNumber": TextFieldSpec(0, (200.0, 187.0, 355.0, 203.0), 9.5, 0),
            "applicantLongtermCareGrade": TextFieldSpec(0, (442.0, 187.0, 536.0, 203.0), 9.5, 0),
            "representativeName": TextFieldSpec(0, (200.0, 207.0, 355.0, 223.0), 10.0, 0),
            "representativeBirthDate": TextFieldSpec(0, (442.0, 207.0, 536.0, 223.0), 9.5, 0),
            "representativeRelation": TextFieldSpec(0, (393.0, 224.2, 435.5, 235.0), 8.5, 1),
            "representativeAddress": TextFieldSpec(0, (200.0, 266.2, 535.0, 279.8), 8.5, 0),
            "representativePhone": TextFieldSpec(0, (200.0, 281.5, 368.0, 294.5), 9.0, 0),
            "representativeMobile": TextFieldSpec(0, (420.0, 281.5, 535.0, 294.5), 9.0, 0),
            "physicalChangeItem": TextFieldSpec(0, (200.0, 300.0, 535.0, 323.5), 9.5, 0),
            "physicalChangeReason": TextFieldSpec(0, (200.0, 326.5, 535.0, 344.8), 9.0, 0),
            "damageProduct": TextFieldSpec(0, (200.0, 359.5, 535.0, 383.0), 9.5, 0),
            "damageReason": TextFieldSpec(0, (200.0, 386.0, 535.0, 404.0), 9.0, 0),
            "otherItem": TextFieldSpec(0, (200.0, 419.0, 535.0, 442.5), 9.5, 0),
            "otherReason": TextFieldSpec(0, (200.0, 446.0, 535.0, 469.5), 9.0, 0),
            "dateYear": TextFieldSpec(0, (238.0, 506.0, 276.5, 519.5), 9.5, 2),
            "dateMonth": TextFieldSpec(0, (290.0, 506.0, 316.5, 519.5), 9.5, 2),
            "dateDay": TextFieldSpec(0, (331.0, 506.0, 357.0, 519.5), 9.5, 2),
            "applicantSignName": TextFieldSpec(0, (392.0, 527.0, 463.0, 540.5), 10.0, 1),
            "representativeSignName": TextFieldSpec(0, (392.0, 542.0, 463.0, 555.5), 10.0, 1),
        },
        checkboxes={
            "category": {
                "damageCheck": MarkFieldSpec(0, (127.8, 116.6, 137.8, 126.6)),
                "physicalChange": MarkFieldSpec(0, (262.7, 116.6, 272.7, 126.6)),
                "other": MarkFieldSpec(0, (437.7, 116.6, 447.7, 126.6)),
            },
        },
        circleMarks={
            "representativeType": {
                "familyOrRelative": MarkFieldSpec(0, (201.0, 224.2, 212.5, 235.2)),
                "socialWorker": MarkFieldSpec(0, (201.0, 234.2, 212.5, 245.2)),
                "dementiaCenterHead": MarkFieldSpec(0, (201.0, 244.0, 212.5, 255.0)),
                "localGovDesignee": MarkFieldSpec(0, (201.0, 254.0, 212.5, 265.0)),
            },
        },
        signatureFields={
            "applicantSignature": MarkFieldSpec(0, (466.0, 522.0, 527.0, 541.5)),
            "representativeSignature": MarkFieldSpec(0, (466.0, 538.5, 527.0, 556.5)),
        },
    ),
    "integratedCare": FormSpec(
        formType="integratedCare",
        displayName="통합지원 신청서",
        templateFile="integrated_care_form.pdf",
        targetPages=(0, 1),
        textFields={
            "applicantName": TextFieldSpec(0, (124.0, 152.0, 193.0, 180.0), 10.5, 1),
            "applicantResidentId": TextFieldSpec(0, (202.0, 164.0, 375.0, 182.0), 10.0, 0),
            "applicantPhone": TextFieldSpec(0, (431.0, 147.8, 536.0, 159.5), 8.5, 0),
            "applicantMobile": TextFieldSpec(0, (431.0, 159.5, 536.0, 171.2), 8.5, 0),
            "applicantEmail": TextFieldSpec(0, (431.0, 171.2, 536.0, 182.8), 8.0, 0),
            "applicantAddress": TextFieldSpec(0, (125.0, 202.0, 534.0, 232.0), 9.5, 0),
            "applicantActualAddress": TextFieldSpec(0, (125.0, 252.0, 534.0, 281.0), 9.5, 0),
            "relativeName": TextFieldSpec(0, (124.0, 354.0, 193.0, 384.0), 10.0, 1),
            "relativePhone": TextFieldSpec(0, (401.0, 351.5, 536.0, 362.5), 8.5, 0),
            "relativeMobile": TextFieldSpec(0, (401.0, 362.8, 536.0, 373.5), 8.5, 0),
            "relativeEmail": TextFieldSpec(0, (401.0, 373.8, 536.0, 385.5), 8.0, 0),
            "relativeAddress": TextFieldSpec(0, (125.0, 403.5, 534.0, 422.5), 9.0, 0),
            "agencyOrgName": TextFieldSpec(0, (206.0, 473.5, 534.0, 487.0), 9.0, 0),
            "agencyOrgAddress": TextFieldSpec(0, (206.0, 488.5, 534.0, 502.2), 9.0, 0),
            "agencyStaffName": TextFieldSpec(0, (206.0, 504.0, 534.0, 517.5), 9.0, 0),
            "agencyStaffPhone": TextFieldSpec(0, (255.0, 519.5, 534.0, 532.5), 9.0, 0),
            "notifyMethodOtherText": TextFieldSpec(0, (492.5, 558.5, 525.5, 571.0), 8.0, 1),
            "guardianName": TextFieldSpec(0, (123.0, 616.0, 181.0, 644.0), 9.5, 1),
            "guardianRelation": TextFieldSpec(0, (187.0, 616.0, 306.0, 644.0), 9.5, 1),
            "guardianPhone": TextFieldSpec(0, (362.0, 612.0, 535.0, 623.0), 8.5, 0),
            "guardianMobile": TextFieldSpec(0, (362.0, 623.7, 535.0, 634.7), 8.5, 0),
            "guardianEmail": TextFieldSpec(0, (362.0, 635.3, 535.0, 646.3), 8.0, 0),
            "dateYear": TextFieldSpec(0, (420.0, 710.5, 453.5, 723.5), 9.5, 2),
            "dateMonth": TextFieldSpec(0, (466.0, 710.5, 485.0, 723.5), 9.5, 2),
            "dateDay": TextFieldSpec(0, (497.5, 710.5, 516.5, 723.5), 9.5, 2),
            "applicantSignName": TextFieldSpec(0, (335.0, 726.0, 462.0, 741.0), 10.0, 1),
            "personalInfoSignName": TextFieldSpec(1, (355.0, 449.5, 464.0, 463.5), 10.0, 1),
            "adminInfoSignName": TextFieldSpec(1, (355.0, 572.0, 464.0, 586.0), 10.0, 1),
            "proxySupportAgencyName": TextFieldSpec(1, (280.5, 634.0, 336.5, 646.0), 8.0, 1),
            "proxySupportSignName": TextFieldSpec(1, (355.0, 689.0, 464.0, 703.0), 10.0, 1),
        },
        checkboxes={
            "relativeRelation": {
                "spouse": MarkFieldSpec(0, (220.1, 358.5, 227.0, 367.5)),
                "parent": MarkFieldSpec(0, (266.0, 358.5, 272.9, 367.5)),
                "child": MarkFieldSpec(0, (304.1, 358.5, 311.0, 367.5)),
                "otherRelative": MarkFieldSpec(0, (219.1, 372.1, 227.3, 381.1)),
                "guardian": MarkFieldSpec(0, (294.3, 372.1, 302.4, 381.1)),
            },
            "notifyTarget": {
                "applicant": MarkFieldSpec(0, (210.1, 540.2, 218.3, 550.2)),
                "relativeOrGuardian": MarkFieldSpec(0, (284.9, 540.2, 293.2, 550.2)),
            },
            "notifyMethod": {
                "paper": MarkFieldSpec(0, (210.1, 560.1, 218.3, 570.1)),
                "email": MarkFieldSpec(0, (249.7, 560.1, 257.9, 570.1)),
                "sms": MarkFieldSpec(0, (342.1, 560.1, 350.3, 570.1)),
                "other": MarkFieldSpec(0, (456.5, 560.1, 464.8, 570.1)),
            },
            "applicantRole": {
                "official": MarkFieldSpec(0, (207.5, 675.9, 218.6, 685.9)),
                "self": MarkFieldSpec(0, (321.8, 675.9, 333.0, 685.9)),
                "relativeOrGuardian": MarkFieldSpec(0, (373.5, 675.9, 384.6, 685.9)),
                "agencyStaff": MarkFieldSpec(0, (465.2, 675.9, 476.3, 685.9)),
            },
            "personalInfoConsent": {
                "agree": MarkFieldSpec(1, (122.7, 451.1, 130.7, 459.2)),
                "disagree": MarkFieldSpec(1, (190.7, 451.1, 198.7, 459.2)),
            },
            "adminInfoConsent": {
                "agree": MarkFieldSpec(1, (122.7, 573.9, 130.7, 581.9)),
                "disagree": MarkFieldSpec(1, (190.7, 573.9, 198.7, 581.9)),
            },
            "proxySupportConsent": {
                "agree": MarkFieldSpec(1, (122.7, 690.5, 130.7, 698.6)),
                "disagree": MarkFieldSpec(1, (190.7, 690.5, 198.7, 698.6)),
            },
        },
        circleMarks={},
        signatureFields={
            "applicantSignature": MarkFieldSpec(0, (468.0, 723.5, 533.0, 742.5)),
            "personalInfoSignature": MarkFieldSpec(1, (468.0, 449.0, 533.0, 467.5)),
            "adminInfoSignature": MarkFieldSpec(1, (468.0, 570.5, 533.0, 588.5)),
            "proxySupportSignature": MarkFieldSpec(1, (468.0, 687.5, 533.0, 705.5)),
        },
    ),
    "longtermCare": FormSpec(
        formType="longtermCare",
        displayName="장기요양인정 신청서",
        templateFile="longterm_care_form.pdf",
        targetPages=(0, 1),
        textFields={
            "applicantName": TextFieldSpec(0, (156.0, 217.5, 292.0, 235.5), 11.0, 0),
            "applicantResidentId": TextFieldSpec(0, (395.0, 217.5, 535.0, 235.5), 10.5, 0),
            "applicantRegisteredAddress": TextFieldSpec(0, (115.0, 260.0, 534.0, 281.5), 10.0, 0),
            "applicantActualAddress": TextFieldSpec(0, (115.0, 303.0, 534.0, 324.0), 10.0, 0),
            "applicantPhone": TextFieldSpec(0, (115.0, 345.5, 534.0, 363.5), 10.0, 0),
            "representativeName": TextFieldSpec(0, (156.0, 370.0, 292.0, 393.0), 10.5, 0),
            "representativeResidentId": TextFieldSpec(0, (395.0, 370.0, 535.0, 393.0), 10.5, 0),
            "representativeAddress": TextFieldSpec(0, (115.0, 416.0, 534.0, 437.0), 10.0, 0),
            "representativePhone": TextFieldSpec(0, (115.0, 457.5, 534.0, 471.5), 9.5, 0),
            "representativeRelation": TextFieldSpec(0, (479.0, 505.5, 530.0, 518.5), 9.0, 1),
            "guardianName": TextFieldSpec(0, (156.0, 658.5, 292.0, 676.0), 10.5, 0),
            "guardianRelation": TextFieldSpec(0, (412.0, 656.5, 535.0, 674.0), 10.0, 0),
            "guardianAddress": TextFieldSpec(0, (156.0, 693.5, 534.0, 712.0), 10.0, 0),
            "guardianPhone": TextFieldSpec(0, (300.0, 731.5, 534.0, 749.0), 10.0, 0),
            "changeReason": TextFieldSpec(1, (65.0, 183.0, 532.0, 206.5), 10.0, 0),
            "dateYear": TextFieldSpec(1, (388.0, 344.5, 428.0, 360.0), 10.5, 2),
            "dateMonth": TextFieldSpec(1, (444.0, 344.5, 470.0, 360.0), 10.5, 2),
            "dateDay": TextFieldSpec(1, (486.0, 344.5, 512.0, 360.0), 10.5, 2),
            "applicantSignName": TextFieldSpec(1, (310.0, 369.5, 440.0, 386.5), 11.0, 1),
            "representativeSignName": TextFieldSpec(1, (310.0, 396.0, 440.0, 413.0), 11.0, 1),
        },
        checkboxes={
            "applicationType": {
                "initialRecognition": MarkFieldSpec(0, (166.5, 79.0, 181.0, 97.0)),
                "renewal": MarkFieldSpec(0, (166.5, 102.5, 181.0, 120.5)),
                "gradeChange": MarkFieldSpec(0, (166.5, 126.0, 181.0, 144.0)),
                "benefitChange": MarkFieldSpec(0, (166.5, 149.5, 181.0, 167.5)),
            },
            "representativeType": {
                "family": MarkFieldSpec(0, (184.9, 506.0, 195.6, 518.0)),
                "relative": MarkFieldSpec(0, (247.3, 506.0, 258.0, 518.0)),
                "interestedPerson": MarkFieldSpec(0, (309.7, 506.0, 320.4, 518.0)),
                "socialWorker": MarkFieldSpec(0, (185.5, 529.4, 196.7, 541.4)),
                "dementiaCenterHead": MarkFieldSpec(0, (185.5, 552.0, 196.7, 564.0)),
                "localGovDesignee": MarkFieldSpec(0, (185.5, 573.6, 196.7, 585.6)),
            },
            "hasGuardian": {
                "yes": MarkFieldSpec(0, (176.9, 619.4, 196.3, 632.4)),
                "no": MarkFieldSpec(0, (372.9, 619.4, 392.4, 632.4)),
            },
            "mailRecipient": {
                "applicant": MarkFieldSpec(1, (185.7, 93.5, 197.6, 105.5)),
                "guardian": MarkFieldSpec(1, (342.1, 93.5, 352.9, 105.5)),
            },
            "mailAddressType": {
                "registeredAddress": MarkFieldSpec(1, (185.5, 137.5, 196.8, 149.5)),
                "actualAddress": MarkFieldSpec(1, (303.8, 137.5, 315.1, 149.5)),
                "guardianAddress": MarkFieldSpec(1, (428.3, 137.5, 439.7, 149.5)),
            },
            "infectiousDisease": {
                "yes": MarkFieldSpec(1, (301.5, 223.3, 313.4, 235.3)),
                "no": MarkFieldSpec(1, (353.2, 223.3, 365.2, 235.3)),
            },
            "mentalIllness": {
                "yes": MarkFieldSpec(1, (301.6, 246.7, 313.7, 258.7)),
                "no": MarkFieldSpec(1, (353.3, 246.7, 365.4, 258.7)),
            },
        },
        circleMarks={},
        signatureFields={
            "applicantSignature": MarkFieldSpec(1, (448.0, 365.5, 529.0, 386.5)),
            "representativeSignature": MarkFieldSpec(1, (448.0, 392.5, 529.0, 413.5)),
        },
    ),
}

def getFormSpec(formType: str) -> FormSpec:
    return formSpecs[formType]
