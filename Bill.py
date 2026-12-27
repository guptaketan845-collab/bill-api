from fastapi import FastAPI
from fastapi.responses import Response, HTMLResponse
from pydantic import BaseModel, Field
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
from datetime import datetime, date, timedelta
import io
import random
import string
import zipfile

app = FastAPI(title="PDF Generator API")

INDIAN_DRIVERS = [
    # Full names
    "Rajesh Kumar", "Amit Sharma", "Suresh Yadav", "Vikram Singh",
    "Manoj Verma", "Rakesh Gupta", "Deepak Tiwari", "Arjun Nair",
    "Sanjay Patel", "Pankaj Mishra", "Nitin Joshi", "Ravi Chauhan",
    "Harish Rawat", "Karan Malhotra", "Dinesh Pandey", "Anil Kumar",
    "Rohit Thakur", "Vikas Dubey", "Sunil Choudhary", "Pradeep Bansal",
    "Ashok Meena", "Mukesh Saini", "Gaurav Arora", "Sachin Kashyap",
    "Rahul Tomar", "Naveen Hooda", "Sumit Ahlawat", "Ajay Dahiya",
    "Yogesh Panchal", "Mahesh Solanki", "Tarun Bhatia", "Vivek Saxena",
    "Kailash Bisht", "Ramesh Negi", "Devendra Rathore", "Alok Srivastava",
    "Pawan Kaushik", "Satish Deshmukh", "Vijay Kulkarni", "Rohan Joshi",
    "Harpreet Singh", "Gurpreet Gill", "Balwinder Kaur", "Jaspreet Singh",
    "Imran Khan", "Salman Ansari", "Faisal Siddiqui", "Arif Qureshi",
    "Naresh Agarwal", "Vinod Rajput", "Sandeep Malik", "Umesh Jha",
    "Chandan Kumar", "Hemant Shinde", "Nikhil Pawar", "Subhash Yadav",
    "Brijesh Pal", "Kamlesh Maurya", "Lokesh Tanwar", "Ritesh Tiwari",

    # First names only
    "Rajesh", "Amit", "Suresh", "Vikram", "Manoj",
    "Deepak", "Sanjay", "Pankaj", "Ravi", "Rohan",
    "Rohit", "Vikas", "Sunil", "Rahul", "Ajay",
    "Arjun", "Imran", "Sandeep", "Mukesh", "Anil"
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

    pdf.setFont("Helvetica-Bold", 18)
    pdf.drawString(50, 740, "Ride Bill / Summary")
    pdf.setFont("Helvetica", 11)
    pdf.drawString(430, 740, f"Type: {trip_label}")
    pdf.line(50, 725, 550, 725)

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


class SingleBillRequest(BaseModel):
    passenger_name: str
    ride_date: str = Field(..., json_schema_extra={"example": "2026-12-27"})
    ride_time: str = Field(..., json_schema_extra={"example": "09:30 AM"})
    pickup_location: str
    drop_location: str
    round_trip: bool = False
    return_time: str = Field(default="06:30 PM", json_schema_extra={"example": "06:30 PM"})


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


class BulkBillRequest(BaseModel):
    passenger_name: str
    start_date: date = Field(..., json_schema_extra={"example": "2026-12-01"})
    end_date: date = Field(..., json_schema_extra={"example": "2026-12-05"})
    start_time: str = Field(..., json_schema_extra={"example": "09:00"})
    end_time: str = Field(..., json_schema_extra={"example": "10:30"})
    pickup_location: str
    drop_location: str
    round_trip: bool = False
    return_start_time: str = Field(default="18:00", json_schema_extra={"example": "18:00"})
    return_end_time: str = Field(default="19:30", json_schema_extra={"example": "19:30"})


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


@app.get("/", response_class=HTMLResponse)
def home():
    return """
    <!DOCTYPE html>
    <html>
    <head>
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Easy Bill Maker</title>
        <style>
            body { font-family: Arial, sans-serif; background: #f4f6f8; margin: 0; padding: 20px; }
            .card { max-width: 480px; margin: 0 auto; background: #fff; padding: 24px; border-radius: 12px; box-shadow: 0 2px 10px rgba(0,0,0,0.08); }
            h2 { margin-top: 0; text-align: center; color: #222; }
            .tabs { display: flex; gap: 8px; margin-bottom: 16px; }
            .tab { flex: 1; padding: 10px; border: 1px solid #ddd; background: #f9f9f9; border-radius: 8px; cursor: pointer; font-weight: bold; }
            .tab.active { background: #1a73e8; color: #fff; border-color: #1a73e8; }
            label { display: block; margin-top: 12px; font-weight: bold; font-size: 14px; color: #333; }
            input[type="text"], input[type="date"], input[type="time"] {
                width: 100%; padding: 10px; margin-top: 4px; border: 1px solid #ccc; border-radius: 6px; box-sizing: border-box; font-size: 14px;
            }
            .checkbox-row { display: flex; align-items: center; gap: 8px; margin-top: 14px; }
            .checkbox-row label { margin: 0; font-weight: normal; }
            button.submit-btn {
                width: 100%; margin-top: 20px; padding: 12px; background: #16a34a; color: #fff; border: none; border-radius: 8px; font-size: 16px; font-weight: bold; cursor: pointer;
            }
            button.submit-btn:hover { background: #15803d; }
            .hidden { display: none; }
            #status { text-align: center; margin-top: 12px; font-size: 14px; color: #555; }
        </style>
    </head>
    <body>
        <div class="card">
            <h2>Easy Bill Maker</h2>
            <div class="tabs">
                <button class="tab active" onclick="showTab('single')">Single Bill</button>
                <button class="tab" onclick="showTab('bulk')">Bulk Bills</button>
            </div>

            <!-- Single Bill Form -->
            <form id="singleForm">
                <label>Passenger Name</label>
                <input type="text" id="s_name" placeholder="Enter name" required>

                <label>Date</label>
                <input type="date" id="s_date" required>

                <label>Time</label>
                <input type="text" id="s_time" value="09:30 AM" required>

                <label>Pickup Location</label>
                <input type="text" id="s_pickup" placeholder="Where ride started" required>

                <label>Drop Location</label>
                <input type="text" id="s_drop" placeholder="Where ride ended" required>

                <div class="checkbox-row">
                    <input type="checkbox" id="s_round" onchange="document.getElementById('s_ret_wrap').classList.toggle('hidden', !this.checked)">
                    <label for="s_round">Round Trip (download 2 bills)</label>
                </div>

                <div id="s_ret_wrap" class="hidden">
                    <label>Return Time</label>
                    <input type="text" id="s_ret_time" value="06:30 PM">
                </div>

                <button type="submit" class="submit-btn">Download Bill</button>
            </form>

            <!-- Bulk Bill Form -->
            <form id="bulkForm" class="hidden">
                <label>Passenger Name</label>
                <input type="text" id="b_name" placeholder="Enter name" required>

                <label>Start Date</label>
                <input type="date" id="b_start_date" required>

                <label>End Date</label>
                <input type="date" id="b_end_date" required>

                <label>Morning Time Range (From – To)</label>
                <div style="display:flex; gap:8px;">
                    <input type="time" id="b_start_time" value="09:00" required>
                    <input type="time" id="b_end_time" value="10:30" required>
                </div>

                <label>Pickup Location</label>
                <input type="text" id="b_pickup" placeholder="Where ride started" required>

                <label>Drop Location</label>
                <input type="text" id="b_drop" placeholder="Where ride ended" required>

                <div class="checkbox-row">
                    <input type="checkbox" id="b_round" onchange="document.getElementById('b_ret_wrap').classList.toggle('hidden', !this.checked)">
                    <label for="b_round">Round Trip (2 bills per day)</label>
                </div>

                <div id="b_ret_wrap" class="hidden">
                    <label>Return Time Range (From – To)</label>
                    <div style="display:flex; gap:8px;">
                        <input type="time" id="b_ret_start" value="18:00">
                        <input type="time" id="b_ret_end" value="19:30">
                    </div>
                </div>

                <button type="submit" class="submit-btn">Download Bulk ZIP</button>
            </form>

            <div id="status"></div>
        </div>

        <script>
            function showTab(tab) {
                document.getElementById('singleForm').classList.toggle('hidden', tab !== 'single');
                document.getElementById('bulkForm').classList.toggle('hidden', tab !== 'bulk');
                document.querySelectorAll('.tab').forEach((btn, i) => {
                    btn.classList.toggle('active', (tab === 'single' && i === 0) || (tab === 'bulk' && i === 1));
                });
                document.getElementById('status').innerText = '';
            }

            async function sendAndDownload(url, payload, defaultFilename) {
                const status = document.getElementById('status');
                status.innerText = 'Creating file... please wait.';
                try {
                    const res = await fetch(url, {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify(payload)
                    });
                    if (!res.ok) throw new Error('Failed to generate bill.');
                    const blob = await res.blob();
                    const link = document.createElement('a');
                    link.href = URL.createObjectURL(blob);
                    link.download = defaultFilename;
                    link.click();
                    URL.revokeObjectURL(link.href);
                    status.innerText = 'Done! Your file is downloaded.';
                } catch (err) {
                    status.innerText = 'Error: ' + err.message;
                }
            }

            document.getElementById('singleForm').addEventListener('submit', (e) => {
                e.preventDefault();
                const isRound = document.getElementById('s_round').checked;
                sendAndDownload('/generate-single-bill', {
                    passenger_name: document.getElementById('s_name').value,
                    ride_date: document.getElementById('s_date').value,
                    ride_time: document.getElementById('s_time').value,
                    pickup_location: document.getElementById('s_pickup').value,
                    drop_location: document.getElementById('s_drop').value,
                    round_trip: isRound,
                    return_time: document.getElementById('s_ret_time').value
                }, isRound ? 'round_trip_bills.zip' : 'ride_bill.pdf');
            });

            document.getElementById('bulkForm').addEventListener('submit', (e) => {
                e.preventDefault();
                sendAndDownload('/generate-bulk-bills', {
                    passenger_name: document.getElementById('b_name').value,
                    start_date: document.getElementById('b_start_date').value,
                    end_date: document.getElementById('b_end_date').value,
                    start_time: document.getElementById('b_start_time').value,
                    end_time: document.getElementById('b_end_time').value,
                    pickup_location: document.getElementById('b_pickup').value,
                    drop_location: document.getElementById('b_drop').value,
                    round_trip: document.getElementById('b_round').checked,
                    return_start_time: document.getElementById('b_ret_start').value,
                    return_end_time: document.getElementById('b_ret_end').value
                }, 'bulk_ride_bills.zip');
            });
        </script>
    </body>
    </html>
    """