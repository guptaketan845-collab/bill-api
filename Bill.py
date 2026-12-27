from fastapi import FastAPI
from fastapi.responses import Response, HTMLResponse
from pydantic import BaseModel, Field
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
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
    "Arjun", "Imran", "Sandeep", "Mukesh", "Anil", "Nagendar"
]

def generate_rider_id() -> str:
    # Matches the long numeric Ride ID style: RD + 19 digits
    digits = "".join(random.choices(string.digits, k=19))
    return f"RD{digits}"

def generate_vehicle_no() -> str:
    # Matches DL/HR format without extra spaces (e.g., DL75F7397)
    state = random.choice(["DL", "HR"])
    if state == "DL":
        rto = random.randint(1, 10)
        series = "".join(random.choices(string.ascii_uppercase, k=random.choice([1, 2])))
        num = random.randint(1000, 9999)
        return f"DL{rto}{series}{num}"
    else:
        rto = random.choice([10, 12, 13, 26, 29, 51, 55, 70])
        series = "".join(random.choices(string.ascii_uppercase, k=2))
        num = random.randint(1000, 9999)
        return f"HR{rto}{series}{num}"

def format_ordinal_date(date_str: str) -> str:
    """Converts '2026-10-24' into 'Oct 24th 2026'."""
    try:
        dt = datetime.strptime(date_str, "%Y-%m-%d")
        day = dt.day
        if 11 <= day <= 13:
            suffix = "th"
        else:
            suffix = {1: "st", 2: "nd", 3: "rd"}.get(day % 10, "th")
        return f"{dt.strftime('%b')} {day}{suffix} {dt.year}"
    except ValueError:
        return date_str

def wrap_text(pdf, text: str, font_name: str, font_size: int, max_width: float):
    words = text.split()
    lines = []
    current_line = ""
    for word in words:
        test_line = f"{current_line} {word}".strip()
        if pdf.stringWidth(test_line, font_name, font_size) <= max_width:
            current_line = test_line
        else:
            if current_line:
                lines.append(current_line)
            current_line = word
    if current_line:
        lines.append(current_line)
    return lines

def create_bill_pdf(
    passenger_name: str,
    ride_date: str,
    ride_time: str,
    pickup_location: str,
    drop_location: str,
    selected_price: str = "458",
    trip_label: str = "One-Way"
) -> bytes:
    buffer = io.BytesIO()
    width, height = letter
    pdf = canvas.Canvas(buffer, pagesize=letter)

    rider_id = generate_rider_id()
    driver_name = random.choice(INDIAN_DRIVERS)
    vehicle_no = generate_vehicle_no()
    vehicle_mode = "Cab Economy"
    formatted_datetime = f"{format_ordinal_date(ride_date)}, {ride_time}"

    margin_x = 50
    right_x = width - 50

    # --- Top Header: Booking History + rapido badge ---
    pdf.setFillColor(colors.HexColor("#111111"))
    pdf.setFont("Helvetica-Bold", 20)
    pdf.drawString(margin_x, height - 60, "Booking History")

    # Yellow rapido badge on the right
    badge_w, badge_h = 84, 30
    badge_x = right_x - badge_w
    badge_y = height - 70
    pdf.setFillColor(colors.HexColor("#F9C935"))
    pdf.roundRect(badge_x, badge_y, badge_w, badge_h, 12, stroke=0, fill=1)
    pdf.setFillColor(colors.HexColor("#111111"))
    pdf.setFont("Helvetica-Bold", 15)
    pdf.drawCentredString(badge_x + badge_w / 2, badge_y + 9, "rapido")

    # Divider line
    pdf.setStrokeColor(colors.HexColor("#E0E0E0"))
    pdf.setLineWidth(1)
    pdf.line(margin_x, height - 85, right_x, height - 85)

    # --- Ride Details Block ---
    y = height - 125
    row_gap = 28
    fields = [
        ("Customer Name", passenger_name),
        ("Ride ID", rider_id),
        ("Driver name", driver_name),
        ("Vehicle Number", vehicle_no),
        ("Mode of Vehicle", vehicle_mode),
        ("Time of Ride", formatted_datetime),
    ]

    for label, value in fields:
        pdf.setFillColor(colors.HexColor("#555555"))
        pdf.setFont("Helvetica", 12)
        pdf.drawString(margin_x, y, label)

        pdf.setFillColor(colors.HexColor("#111111"))
        pdf.setFont("Helvetica-Bold", 12)
        pdf.drawRightString(right_x, y, str(value))
        y -= row_gap

    # --- Selected Price Highlight Box ---
    y -= 10
    box_h = 54
    pdf.setFillColor(colors.HexColor("#F7F8FA"))
    pdf.setStrokeColor(colors.HexColor("#E2E5E9"))
    pdf.roundRect(margin_x, y - box_h + 15, right_x - margin_x, box_h, 8, stroke=1, fill=1)

    pdf.setFillColor(colors.HexColor("#333333"))
    pdf.setFont("Helvetica-Bold", 13)
    pdf.drawString(margin_x + 16, y - 16, "Selected Price")

    pdf.setFillColor(colors.HexColor("#111111"))
    pdf.setFont("Helvetica-Bold", 18)
    pdf.drawRightString(right_x - 16, y - 18, f"Rs. {selected_price}")

    # --- Pickup & Drop Locations ---
    y -= (box_h + 25)
    pdf.setFillColor(colors.HexColor("#222222"))
    pdf.setFont("Helvetica-Bold", 11)
    pdf.drawString(margin_x, y, "Pickup & Drop Locations")
    y -= 24

    # Pickup dot (green)
    pdf.setFillColor(colors.HexColor("#16A34A"))
    pdf.circle(margin_x + 6, y + 4, 4, stroke=0, fill=1)
    pdf.setFillColor(colors.HexColor("#111111"))
    pdf.setFont("Helvetica", 11)
    pickup_lines = wrap_text(pdf, pickup_location, "Helvetica", 11, right_x - margin_x - 28)
    for line in pickup_lines:
        pdf.drawString(margin_x + 22, y, line)
        y -= 16

    # Connecting line between dots
    y -= 10

    # Drop dot (red)
    pdf.setFillColor(colors.HexColor("#DC2626"))
    pdf.circle(margin_x + 6, y + 4, 4, stroke=0, fill=1)
    pdf.setFillColor(colors.HexColor("#111111"))
    pdf.setFont("Helvetica", 11)
    drop_lines = wrap_text(pdf, drop_location, "Helvetica", 11, right_x - margin_x - 28)
    for line in drop_lines:
        pdf.drawString(margin_x + 22, y, line)
        y -= 16

    # --- Bottom Disclaimers ---
    footer_y = 95
    pdf.setStrokeColor(colors.HexColor("#E0E0E0"))
    pdf.line(margin_x, footer_y + 20, right_x, footer_y + 20)

    pdf.setFillColor(colors.HexColor("#666666"))
    pdf.setFont("Helvetica", 8.5)
    disclaimer_1 = (
        "This document is issued on request by the passenger. Rapido does not collect any fee/commission "
        "from passengers and shall not issue tax invoices to the passengers under this segment. "
        "The document may be used for all official / reimbursement purposes."
    )
    for line in wrap_text(pdf, disclaimer_1, "Helvetica", 8.5, right_x - margin_x):
        pdf.drawString(margin_x, footer_y, line)
        footer_y -= 12

    footer_y -= 6
    disclaimer_2 = "*Selected Price refers to the initial price decided between User and Drivers from the estimated price range"
    pdf.setFont("Helvetica-Oblique", 8.5)
    pdf.drawString(margin_x, footer_y, disclaimer_2)

    pdf.save()
    buffer.seek(0)
    return buffer.getvalue()


class SingleBillRequest(BaseModel):
    passenger_name: str
    ride_date: str = Field(..., json_schema_extra={"example": "2026-10-24"})
    ride_time: str = Field(..., json_schema_extra={"example": "08:20 AM"})
    pickup_location: str
    drop_location: str
    selected_price: str = Field(default="458", json_schema_extra={"example": "458"})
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
            selected_price=data.selected_price,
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
            selected_price=data.selected_price,
            trip_label="Outbound"
        )
        inbound = create_bill_pdf(
            passenger_name=data.passenger_name,
            ride_date=data.ride_date,
            ride_time=data.return_time,
            pickup_location=data.drop_location,
            drop_location=data.pickup_location,
            selected_price=data.selected_price,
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
    selected_price: str = Field(default="458", json_schema_extra={"example": "458"})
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
    return datetime(2000, 1, 1, chosen // 60, chosen % 60).strftime("%I:%M %p").lstrip("0")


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
                selected_price=data.selected_price,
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
                    selected_price=data.selected_price,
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
            input[type="text"], input[type="date"], input[type="time"], input[type="number"] {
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
                <label>Customer Name</label>
                <input type="text" id="s_name" placeholder="Enter name" required>

                <label>Date</label>
                <input type="date" id="s_date" required>

                <label>Time</label>
                <input type="text" id="s_time" value="08:20 AM" required>

                <label>Selected Price (Rs.)</label>
                <input type="number" id="s_price" value="458" required>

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
                <label>Customer Name</label>
                <input type="text" id="b_name" placeholder="Enter name" required>

                <label>Start Date</label>
                <input type="date" id="b_start_date" required>

                <label>End Date</label>
                <input type="date" id="b_end_date" required>

                <label>Morning Time Range (From – To)</label>
                <div style="display:flex; gap:8px;">
                    <input type="time" id="b_start_time" value="08:00" required>
                    <input type="time" id="b_end_time" value="09:30" required>
                </div>

                <label>Selected Price (Rs.)</label>
                <input type="number" id="b_price" value="458" required>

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
                    selected_price: document.getElementById('s_price').value,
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
                    selected_price: document.getElementById('b_price').value,
                    round_trip: document.getElementById('b_round').checked,
                    return_start_time: document.getElementById('b_ret_start').value,
                    return_end_time: document.getElementById('b_ret_end').value
                }, 'bulk_ride_bills.zip');
            });
        </script>
    </body>
    </html>
    """