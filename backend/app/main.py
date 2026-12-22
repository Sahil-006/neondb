import re
from typing import Annotated, Literal

from fastapi import BackgroundTasks, FastAPI
from pydantic import BaseModel, StringConstraints, field_validator

from app.dashboard import router as dashboard_router
from app.leads import create_enquiry, send_notifications
from app.payments import router as payments_router
from app.test_tools import router as test_router

app = FastAPI(title="Prowider Mini")
app.include_router(dashboard_router)
app.include_router(payments_router)
app.include_router(test_router)

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]


class Enquiry(BaseModel):
    name: Text
    mobile: str
    city: Text
    service_id: Literal[1, 2, 3]
    description: Text

    @field_validator("mobile")
    @classmethod
    def normalise_mobile(cls, value: str) -> str:
        digits = re.sub(r"[\s\-+()]", "", value)
        if len(digits) == 12 and digits.startswith("91"):
            digits = digits[2:]
        if not re.fullmatch(r"[0-9]{10}", digits):
            raise ValueError("Enter a valid 10-digit mobile number")
        return digits


@app.post("/api/leads", status_code=201)
def create_lead(enquiry: Enquiry, background: BackgroundTasks):
    result = create_enquiry(enquiry.model_dump())
    background.add_task(send_notifications, result["id"])
    return result