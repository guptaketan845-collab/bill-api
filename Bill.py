from fastapi import FastAPI
from fastapi.responses import Response, HTMLResponse
from pydantic import BaseModel, Field
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from pypdf import PdfReader, PdfWriter
from datetime import datetime, date, timedelta
import io
import os
import random
import string
import zipfile

app = FastAPI(title="PDF Generator API")

TEMPLATE_PATH = "template.pdf"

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


def make_bill_filename(passenger_name: str, date_str: str, time_str: str) -> str:
    # First name only
    first_name = passenger_name.strip().split()[0] if passenger_name.strip() else "Bill"

    # Day only (no month or year)
    try:
        day_num = datetime.strptime(date_str, "%Y-%m-%d").day
    except ValueError:
        day_num = date_str

    # 'mo' for AM (morning), 'ni' for PM (night/evening)
    period = "ni" if "PM" in time_str.upper() else "mo"
    return f"{first_name} {day_num} {period}.pdf"


def generate_rider_id() -> str:
    digits = "".join(random.choices(string.digits, k=19))
    return f"RD{digits}"


def generate_vehicle_no() -> str:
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


def pick_price_in_range(min_price: int, max_price: int) -> str:
    low, high = min(min_price, max_price), max(min_price, max_price)
    return str(random.randint(low, high))


def format_ordinal_date(date_str: str) -> str:
    try:
        dt = datetime.strptime(date_str, "%Y-%m-%d")
        day = dt.day
        suffix = "th" if 11 <= day <= 13 else {1: "st", 2: "nd", 3: "rd"}.get(day % 10, "th")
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
    rider_id = generate_rider_id()
    driver_name = random.choice(INDIAN_DRIVERS)
    vehicle_no = generate_vehicle_no()
    formatted_datetime = f"{format_ordinal_date(ride_date)}, {ride_time}"

    # --- MODE 1: Use your exact template.pdf overlay if it exists ---
    if os.path.exists(TEMPLATE_PATH):
        reader = PdfReader(TEMPLATE_PATH)
        base_page = reader.pages[0]
        page_width = float(base_page.mediabox.width)
        page_height = float(base_page.mediabox.height)

        overlay_buf = io.BytesIO()
        c = canvas.Canvas(overlay_buf, pagesize=(page_width, page_height))

        def replace_field(x, y, w, h, text, font="Helvetica", size=10, align="left", bg=colors.white):
            c.setFillColor(bg)
            c.rect(x, y - 3, w, h, stroke=0, fill=1)
            c.setFillColor(colors.black)
            c.setFont(font, size)
            if align == "right":
                c.drawRightString(x + w - 2, y, str(text))
            else:
                c.drawString(x, y, str(text))

        right_edge = 555  # Matches the exact right margin of your template

        # Right-aligned ride details (white background)
        replace_field(300, 740.7, right_edge - 300, 14, passenger_name, font="Helvetica", size=10.5, align="right")
        replace_field(300, 719.8, right_edge - 300, 14, rider_id,       font="Helvetica", size=10.5, align="right")
        replace_field(300, 698.9, right_edge - 300, 14, driver_name,    font="Helvetica", size=10.5, align="right")
        replace_field(300, 678.0, right_edge - 300, 14, vehicle_no,     font="Helvetica", size=10.5, align="right")
        replace_field(300, 657.1, right_edge - 300, 14, "Cab Economy",  font="Helvetica", size=10.5, align="right")
        replace_field(300, 636.2, right_edge - 300, 14, formatted_datetime, font="Helvetica", size=10.5, align="right")

        # Selected Price (matched to the height of the original '₹' symbol)
        replace_field(285.4, 548.0, 110, 28, str(selected_price), font="Helvetica-Bold", size=25, align="left")

        # Pickup & Drop Locations (light gray background to match the template card)
        gray_bg = colors.HexColor("#F5F5F5")
        replace_field(78, 485.4, 460, 15, pickup_location, font="Helvetica", size=10, align="left", bg=gray_bg)
        replace_field(78, 447.4, 460, 15, drop_location,   font="Helvetica", size=10, align="left", bg=gray_bg)

        c.save()
        overlay_buf.seek(0)

        overlay_reader = PdfReader(overlay_buf)

        # pypdf 7.x fix: attach page to writer BEFORE merging
        writer = PdfWriter()
        writer.add_page(base_page)
        writer.pages[0].merge_page(overlay_reader.pages[0])

        out_buf = io.BytesIO()
        writer.write(out_buf)
        out_buf.seek(0)
        return out_buf.getvalue()

    # --- MODE 2: Fallback drawn layout (only runs if template.pdf is missing) ---
    buffer = io.BytesIO()
    width, height = letter
    pdf = canvas.Canvas(buffer, pagesize=letter)
    margin_x = 50
    right_x = width - 50

    pdf.setFillColor(colors.HexColor("#111111"))
    pdf.setFont("Helvetica-Bold", 20)
    pdf.drawString(margin_x, height - 60, "Booking History")

    badge_w, badge_h = 84, 30
    badge_x = right_x - badge_w
    badge_y = height - 70
    pdf.setFillColor(colors.HexColor("#F9C935"))
    pdf.roundRect(badge_x, badge_y, badge_w, badge_h, 12, stroke=0, fill=1)
    pdf.setFillColor(colors.HexColor("#111111"))
    pdf.setFont("Helvetica-Bold", 15)
    pdf.drawCentredString(badge_x + badge_w / 2, badge_y + 9, "rapido")

    pdf.setStrokeColor(colors.HexColor("#E0E0E0"))
    pdf.line(margin_x, height - 85, right_x, height - 85)

    y = height - 125
    fields = [
        ("Customer Name", passenger_name),
        ("Ride ID", rider_id),
        ("Driver name", driver_name),
        ("Vehicle Number", vehicle_no),
        ("Mode of Vehicle", "Cab Economy"),
        ("Time of Ride", formatted_datetime),
    ]
    for label, value in fields:
        pdf.setFillColor(colors.HexColor("#555555"))
        pdf.setFont("Helvetica", 12)
        pdf.drawString(margin_x, y, label)
        pdf.setFillColor(colors.HexColor("#111111"))
        pdf.setFont("Helvetica-Bold", 12)
        pdf.drawRightString(right_x, y, str(value))
        y -= 28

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

    y -= (box_h + 25)
    pdf.setFillColor(colors.HexColor("#222222"))
    pdf.setFont("Helvetica-Bold", 11)
    pdf.drawString(margin_x, y, "Pickup & Drop Locations")
    y -= 24

    pdf.setFillColor(colors.HexColor("#16A34A"))
    pdf.circle(margin_x + 6, y + 4, 4, stroke=0, fill=1)
    pdf.setFillColor(colors.HexColor("#111111"))
    pdf.setFont("Helvetica", 11)
    for line in wrap_text(pdf, pickup_location, "Helvetica", 11, right_x - margin_x - 28):
        pdf.drawString(margin_x + 22, y, line)
        y -= 16

    y -= 10
    pdf.setFillColor(colors.HexColor("#DC2626"))
    pdf.circle(margin_x + 6, y + 4, 4, stroke=0, fill=1)
    pdf.setFillColor(colors.HexColor("#111111"))
    pdf.setFont("Helvetica", 11)
    for line in wrap_text(pdf, drop_location, "Helvetica", 11, right_x - margin_x - 28):
        pdf.drawString(margin_x + 22, y, line)
        y -= 16

    pdf.save()
    buffer.seek(0)
    return buffer.getvalue()


class SingleBillRequest(BaseModel):
    passenger_name: str
    ride_date: str = Field(..., json_schema_extra={"example": "2026-10-24"})
    ride_time: str = Field(..., json_schema_extra={"example": "08:20 AM"})
    pickup_location: str
    drop_location: str
    min_price: int = Field(default=420, json_schema_extra={"example": 420})
    max_price: int = Field(default=480, json_schema_extra={"example": 480})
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
            selected_price=pick_price_in_range(data.min_price, data.max_price),
            trip_label="One-Way"
        )
        fname = make_bill_filename(data.passenger_name, data.ride_date, data.ride_time)
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{fname}"'}
        )

    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        outbound = create_bill_pdf(
            passenger_name=data.passenger_name,
            ride_date=data.ride_date,
            ride_time=data.ride_time,
            pickup_location=data.pickup_location,
            drop_location=data.drop_location,
            selected_price=pick_price_in_range(data.min_price, data.max_price),
            trip_label="Outbound"
        )
        inbound = create_bill_pdf(
            passenger_name=data.passenger_name,
            ride_date=data.ride_date,
            ride_time=data.return_time,
            pickup_location=data.drop_location,
            drop_location=data.pickup_location,
            selected_price=pick_price_in_range(data.min_price, data.max_price),
            trip_label="Return"
        )
        zf.writestr(make_bill_filename(data.passenger_name, data.ride_date, data.ride_time), outbound)
        zf.writestr(make_bill_filename(data.passenger_name, data.ride_date, data.return_time), inbound)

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
    min_price: int = Field(default=420, json_schema_extra={"example": 420})
    max_price: int = Field(default=480, json_schema_extra={"example": 480})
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
                selected_price=pick_price_in_range(data.min_price, data.max_price),
                trip_label="Outbound" if data.round_trip else "One-Way"
            )
            zf.writestr(make_bill_filename(data.passenger_name, date_str, go_time), outbound)

            if data.round_trip:
                ret_time = random_time_in_range(data.return_start_time, data.return_end_time)
                inbound = create_bill_pdf(
                    passenger_name=data.passenger_name,
                    ride_date=date_str,
                    ride_time=ret_time,
                    pickup_location=data.drop_location,
                    drop_location=data.pickup_location,
                    selected_price=pick_price_in_range(data.min_price, data.max_price),
                    trip_label="Return"
                )
                zf.writestr(make_bill_filename(data.passenger_name, date_str, ret_time), inbound)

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

            <form id="singleForm">
                <label>Customer Name</label>
                <input type="text" id="s_name" placeholder="Enter name" required>

                <label>Date</label>
                <input type="date" id="s_date" required>

                <label>Time</label>
                <input type="text" id="s_time" value="08:20 AM" required>

                <label>Price Range (Min – Max Rs.)</label>
                <div style="display:flex; gap:8px;">
                    <input type="number" id="s_min_price" value="420" placeholder="Min" required>
                    <input type="number" id="s_max_price" value="480" placeholder="Max" required>
                </div>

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

                <label>Price Range (Min – Max Rs.)</label>
                <div style="display:flex; gap:8px;">
                    <input type="number" id="b_min_price" value="420" placeholder="Min" required>
                    <input type="number" id="b_max_price" value="480" placeholder="Max" required>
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
                const fullName = document.getElementById('s_name').value.trim();
                const firstName = fullName.split(/\\s+/)[0] || 'Bill';
                const dateVal = document.getElementById('s_date').value;
                const dayNum = dateVal ? parseInt(dateVal.split('-')[2], 10) : '';
                const timeVal = document.getElementById('s_time').value;
                const period = timeVal.toUpperCase().includes('PM') ? 'ni' : 'mo';
                const singleName = `${firstName} ${dayNum} ${period}.pdf`;

                sendAndDownload('/generate-single-bill', {
                    passenger_name: fullName,
                    ride_date: dateVal,
                    ride_time: timeVal,
                    pickup_location: document.getElementById('s_pickup').value,
                    drop_location: document.getElementById('s_drop').value,
                    min_price: parseInt(document.getElementById('s_min_price').value, 10),
                    max_price: parseInt(document.getElementById('s_max_price').value, 10),
                    round_trip: isRound,
                    return_time: document.getElementById('s_ret_time').value
                }, isRound ? 'round_trip_bills.zip' : singleName);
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
                    min_price: parseInt(document.getElementById('b_min_price').value, 10),
                    max_price: parseInt(document.getElementById('b_max_price').value, 10),
                    round_trip: document.getElementById('b_round').checked,
                    return_start_time: document.getElementById('b_ret_start').value,
                    return_end_time: document.getElementById('b_ret_end').value
                }, 'bulk_ride_bills.zip');
            });
        </script>
    </body>
    </html>
    """