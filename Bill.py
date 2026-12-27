from fastapi import FastAPI
from fastapi.responses import Response
from pydantic import BaseModel, Field
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
from datetime import datetime, date, timedelta
import io
import random
import string
import zipfile

app = FastAPI(title="PDF Generator API")

# Sample Indian driver names
INDIAN_DRIVERS = [
    "Rajesh Kumar", "Amit Sharma", "Suresh Yadav", "Vikram Singh",
    "Manoj Verma", "Rakesh Gupta", "Deepak Tiwari", "Arjun Nair",
    "Sanjay Patel", "Pankaj Mishra", "Nitin Joshi", "Ravi Chauhan",
    "Harish Rawat", "Karan Malhotra", "Dinesh Pandey", "Anil Kumar"
]

def generate_rider_id() -> str:
    chars = string.ascii_uppercase + string.digits
    return "RD" + "".join(random.choices(chars, k=8))

def generate_vehicle_no() -> str:
    state = random.choice(["DL", "HR"])
    if state == "DL":
        rto = random.randint(1, 10)
        series = "".join(random.choices(string.ascii_uppercase, k=2))
        num = random.randint(1000, 9999)
        return f"DL {rto:02d} {series} {num}"
    else:
        rto = random.choice([10, 12, 13, 26, 29, 51, 55, 70])
        series = "".join(random.choices(string.ascii_uppercase, k=2))
        num = random.randint(1000, 9999)
        return f"HR {rto:02d} {series} {num}"

def create_bill_pdf(
    passenger_name: str,
    ride_date: str,
    ride_time: str,
    pickup_location: str,
    drop_location: str,
    trip_label: str = "Single Trip"
) -> bytes:
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=letter)

    rider_id = generate_rider_id()
    driver_name = random.choice(INDIAN_DRIVERS)
    vehicle_no = generate_vehicle_no()
    vehicle_mode = "Cab Economy"

    # Header
    pdf.setFont("Helvetica-Bold", 18)
    pdf.drawString(50, 740, "Ride Bill / Summary")
    pdf.setFont("Helvetica", 11)
    pdf.drawString(430, 740, f"Type: {trip_label}")
    pdf.line(50, 725, 550, 725)

    # Bill details
    y = 690
    line_gap = 26
    fields = [
        ("Rider ID", rider_id),
        ("Passenger Name", passenger_name),
        ("Driver Name", driver_name),
        ("Vehicle No.", vehicle_no),
        ("Vehicle Mode", vehicle_mode),
        ("Date", ride_date),
        ("Time", ride_time),
        ("Pickup Location", pickup_location),
        ("Drop Location", drop_location),
    ]

    for label, value in fields:
        pdf.setFont("Helvetica-Bold", 12)
        pdf.drawString(50, y, f"{label}:")
        pdf.setFont("Helvetica", 12)
        pdf.drawString(190, y, str(value))
        y -= line_gap

    pdf.save()
    buffer.seek(0)
    return buffer.getvalue()


# ---------- 1. Single Bill (or 1 Round Trip = 2 Bills) ----------
class SingleBillRequest(BaseModel):
    passenger_name: str
    ride_date: str = Field(..., example="2026-12-27")
    ride_time: str = Field(..., example="09:30 AM")
    pickup_location: str
    drop_location: str
    round_trip: bool = False
    return_time: str = Field(default="06:30 PM", example="06:30 PM")


@app.post("/generate-single-bill")
def generate_single_bill(data: SingleBillRequest):
    if not data.round_trip:
        pdf_bytes = create_bill_pdf(
            passenger_name=data.passenger_name,
            ride_date=data.ride_date,
            ride_time=data.ride_time,
            pickup_location=data.pickup_location,
            drop_location=data.drop_location,
            trip_label="One-Way"
        )
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": "attachment; filename=ride_bill.pdf"}
        )

    # If round_trip is True, bundle 2 PDFs into a ZIP file
    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        outbound = create_bill_pdf(
            passenger_name=data.passenger_name,
            ride_date=data.ride_date,
            ride_time=data.ride_time,
            pickup_location=data.pickup_location,
            drop_location=data.drop_location,
            trip_label="Outbound"
        )
        inbound = create_bill_pdf(
            passenger_name=data.passenger_name,
            ride_date=data.ride_date,
            ride_time=data.return_time,
            pickup_location=data.drop_location,
            drop_location=data.pickup_location,
            trip_label="Return"
        )
        zf.writestr(f"{data.ride_date}_outbound.pdf", outbound)
        zf.writestr(f"{data.ride_date}_return.pdf", inbound)

    zip_buffer.seek(0)
    return Response(
        content=zip_buffer.getvalue(),
        media_type="application/zip",
        headers={"Content-Disposition": "attachment; filename=round_trip_bills.zip"}
    )


# ---------- 2. Bulk Bills (Date Range + Time Range + Round Trip) ----------
class BulkBillRequest(BaseModel):
    passenger_name: str
    start_date: date = Field(..., example="2026-12-01")
    end_date: date = Field(..., example="2026-12-05")
    start_time: str = Field(..., example="09:00", description="24-hr format HH:MM")
    end_time: str = Field(..., example="10:30", description="24-hr format HH:MM")
    pickup_location: str
    drop_location: str
    round_trip: bool = False
    return_start_time: str = Field(default="18:00", example="18:00", description="24-hr format HH:MM")
    return_end_time: str = Field(default="19:30", example="19:30", description="24-hr format HH:MM")


def random_time_in_range(start_hm: str, end_hm: str) -> str:
    t1 = datetime.strptime(start_hm, "%H:%M")
    t2 = datetime.strptime(end_hm, "%H:%M")
    start_min = t1.hour * 60 + t1.minute
    end_min = t2.hour * 60 + t2.minute
    if end_min < start_min:
        start_min, end_min = end_min, start_min
    chosen = random.randint(start_min, end_min)
    return datetime(2000, 1, 1, chosen // 60, chosen % 60).strftime("%I:%M %p")


@app.post("/generate-bulk-bills")
def generate_bulk_bills(data: BulkBillRequest):
    if data.end_date < data.start_date:
        return Response(content="end_date must be on or after start_date", status_code=400)

    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        current = data.start_date
        while current <= data.end_date:
            date_str = current.strftime("%Y-%m-%d")
            go_time = random_time_in_range(data.start_time, data.end_time)

            outbound = create_bill_pdf(
                passenger_name=data.passenger_name,
                ride_date=date_str,
                ride_time=go_time,
                pickup_location=data.pickup_location,
                drop_location=data.drop_location,
                trip_label="Outbound" if data.round_trip else "One-Way"
            )
            zf.writestr(f"{date_str}_outbound.pdf", outbound)

            if data.round_trip:
                ret_time = random_time_in_range(data.return_start_time, data.return_end_time)
                inbound = create_bill_pdf(
                    passenger_name=data.passenger_name,
                    ride_date=date_str,
                    ride_time=ret_time,
                    pickup_location=data.drop_location,
                    drop_location=data.pickup_location,
                    trip_label="Return"
                )
                zf.writestr(f"{date_str}_return.pdf", inbound)

            current += timedelta(days=1)

    zip_buffer.seek(0)
    return Response(
        content=zip_buffer.getvalue(),
        media_type="application/zip",
        headers={"Content-Disposition": "attachment; filename=bulk_ride_bills.zip"}
    )


@app.get("/")
def home():
    return {"message": "API is running! Go to /docs to test it."}