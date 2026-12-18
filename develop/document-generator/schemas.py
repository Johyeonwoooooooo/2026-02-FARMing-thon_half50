from datetime import datetime
from typing import Optional, Union, Literal, List
from pydantic import BaseModel, Field


class ApplicationDate(BaseModel):
    year: int
    month: int
    day: int


def parseApplicationDate(dateValue: Optional[Union[str, ApplicationDate, dict]] = None) -> ApplicationDate:
    if dateValue is None or (isinstance(dateValue, str) and dateValue.strip() == ""):
        todayDate = datetime.now().date()
        return ApplicationDate(year=todayDate.year, month=todayDate.month, day=todayDate.day)

    if isinstance(dateValue, ApplicationDate):
        return dateValue

    if isinstance(dateValue, dict):
        return ApplicationDate.model_validate(dateValue)

    if isinstance(dateValue, str):
        dateFormats = ["%Y-%m-%d", "%Y.%m.%d", "%Y/%m/%d"]
        for dateFormat in dateFormats:
            try:
                parsedDate = datetime.strptime(dateValue, dateFormat)
                return ApplicationDate(year=parsedDate.year, month=parsedDate.month, day=parsedDate.day)
            except ValueError:
                continue
        raise ValueError(f"Invalid date format: {dateValue}")

    raise ValueError(f"Unsupported date value: {dateValue!r}")


class ApplicantInfo(BaseModel):
    name: str
    birthDate: Optional[str] = None
    residentId: Optional[str] = None
    address: str
    actualAddress: Optional[str] = None
    phone: Optional[str] = None
    mobile: Optional[str] = None
    email: Optional[str] = None
    longtermCareNumber: Optional[str] = None
    longtermCareGrade: Optional[str] = None


class RepresentativeInfo(BaseModel):
    name: str
    birthDate: Optional[str] = None
    residentId: Optional[str] = None
    relation: Optional[str] = None
    representativeType: Optional[str] = None
    address: Optional[str] = None
    phone: Optional[str] = None
    mobile: Optional[str] = None
    email: Optional[str] = None


class GuardianInfo(BaseModel):
    name: str
    relation: Optional[str] = None
    address: Optional[str] = None
    phone: Optional[str] = None
    mobile: Optional[str] = None
    email: Optional[str] = None


class AgencyStaffInfo(BaseModel):
    organizationName: Optional[str] = None
    organizationAddress: Optional[str] = None
    staffName: Optional[str] = None
    staffPhone: Optional[str] = None


class ConsentOptions(BaseModel):
    personalInfoAgree: Optional[bool] = True
    adminInfoAgree: Optional[bool] = True
    proxySupportAgree: Optional[bool] = None
    proxySupportAgencyName: Optional[str] = None


class WelfareEquipmentPayload(BaseModel):
    category: Literal["damageCheck", "physicalChange", "other"] = "physicalChange"
    applicant: ApplicantInfo
    representative: Optional[RepresentativeInfo] = None
    physicalChangeItem: Optional[str] = None
    physicalChangeReason: Optional[str] = None
    damageProduct: Optional[str] = None
    damageReason: Optional[str] = None
    otherItem: Optional[str] = None
    otherReason: Optional[str] = None
    applicationDate: Optional[Union[str, ApplicationDate]] = None
    signerRole: Literal["applicant", "representative"] = "applicant"
    signerName: Optional[str] = None
    signatureImage: Optional[str] = None


class IntegratedCarePayload(BaseModel):
    applicant: ApplicantInfo
    relative: Optional[RepresentativeInfo] = None
    agencyStaff: Optional[AgencyStaffInfo] = None
    notifyTarget: Literal["applicant", "relativeOrGuardian"] = "applicant"
    notifyMethods: List[Literal["paper", "email", "sms", "other"]] = Field(default_factory=lambda: ["sms"])
    notifyMethodOtherText: Optional[str] = None
    guardian: Optional[GuardianInfo] = None
    applicantRole: Literal["official", "self", "relativeOrGuardian", "agencyStaff"] = "self"
    consents: ConsentOptions = Field(default_factory=ConsentOptions)
    consentSignatures: Optional[dict[str,str]] = None
    applicationDate: Optional[Union[str, ApplicationDate]] = None
    signerName: Optional[str] = None
    signatureImage: Optional[str] = None


class LongtermCarePayload(BaseModel):
    applicationType: Literal["initialRecognition", "renewal", "gradeChange", "benefitChange"] = "initialRecognition"
    applicant: ApplicantInfo
    representative: Optional[RepresentativeInfo] = None
    hasGuardian: bool = False
    guardian: Optional[GuardianInfo] = None
    mailRecipient: Literal["applicant", "guardian"] = "applicant"
    mailAddressType: Literal["registeredAddress", "actualAddress", "guardianAddress"] = "registeredAddress"
    changeReason: Optional[str] = None
    hasInfectiousDisease: bool = False
    hasMentalIllness: bool = False
    applicationDate: Optional[Union[str, ApplicationDate]] = None
    signerRole: Literal["applicant", "representative"] = "applicant"
    signerName: Optional[str] = None
    signatureImage: Optional[str] = None


payloadModelMap: dict[str, type[BaseModel]] = {
    "welfareEquipment": WelfareEquipmentPayload,
    "integratedCare": IntegratedCarePayload,
    "longtermCare": LongtermCarePayload,
}


def validateFormPayload(formType: str, payload: Union[BaseModel, dict]) -> BaseModel:
    payloadModelClass = payloadModelMap.get(formType)
    if payloadModelClass is None:
        raise ValueError(f"Unknown formType: {formType}")
    if isinstance(payload, dict):
        return payloadModelClass.model_validate(payload)
    if isinstance(payload, payloadModelClass):
        return payload
    raise ValueError(f"Payload is not an instance of {payloadModelClass.__name__}")
