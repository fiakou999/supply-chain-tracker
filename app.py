from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from datetime import datetime
import random
import smtplib
from sqlalchemy import create_engine, Column, Integer, String, Float
from sqlalchemy.orm import declarative_base, sessionmaker

DATABASE_URL = "sqlite:///./data.db"

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()

app = FastAPI()

# mémoire simple (remplace la base de données)
previous_data = {}
history = []

def save_history(data):
    history.append({
        "time": datetime.now().isoformat(),
        "data": data,
    })


def send_email(message):
    sender = "tonemail@gmail.com"
    password = "ton_mot_de_passe"
    receiver = "tonemail@gmail.com"

    server = smtplib.SMTP("smtp.gmail.com", 587)
    server.starttls()
    server.login(sender, password)

    server.sendmail(sender, receiver, message)
    server.quit()


def get_data():
    return [
        {
            "name": "STM32",
            "price": round(random.uniform(2.5, 5.5), 2),
            "stock": random.randint(100, 600),
            "lead_time": random.randint(5, 20),
        },
        {
            "name": "ESP32",
            "price": round(random.uniform(2.0, 4.0), 2),
            "stock": random.randint(50, 300),
            "lead_time": random.randint(3, 10),
        },
    ]

def get_real_data():
    # simulation API (remplace plus tard par DigiKey)
    return [
        {"name": "STM32", "price": 3.5, "stock": 420, "lead_time": 10},
        {"name": "ESP32", "price": 2.9, "stock": 180, "lead_time": 6},
    ]


class Component(Base):
    __tablename__ = "components"

    id = Column(Integer, primary_key=True)
    name = Column(String)
    price = Column(Float)
    stock = Column(Integer)
    lead_time = Column(Integer)


class History(Base):
    __tablename__ = "history"

    id = Column(Integer, primary_key=True)
    name = Column(String)
    price = Column(Float)
    stock = Column(Integer)
    lead_time = Column(Integer)
    timestamp = Column(String, default=lambda: datetime.utcnow().isoformat())


Base.metadata.create_all(bind=engine)

def detect_changes(data):
    db = SessionLocal()
    alerts = []

    for item in data:
        comp = db.query(Component).filter_by(name=item["name"]).first()

        if comp:
            if item["price"] > comp.price * 1.1:
                alerts.append(f"PRICE ↑ {item['name']}")

            # update
            comp.price = item["price"]
            comp.stock = item["stock"]
            comp.lead_time = item["lead_time"]

        else:
            new_comp = Component(**item)
            db.add(new_comp)

        history_entry = History(
            name=item["name"],
            price=item["price"],
            stock=item["stock"],
            lead_time=item["lead_time"],
        )
        db.add(history_entry)

    db.commit()
    db.close()

    if alerts:
        send_email("\n".join(alerts))

    return alerts


@app.get("/check")
def check():
    data = get_real_data()
    alerts = detect_changes(data)
    save_history(data)
    return {
        "checked_at": datetime.utcnow().isoformat() + "Z",
        "alerts": alerts,
        "data": data,
    }


@app.get("/dashboard", response_class=HTMLResponse)
def dashboard():
    data = get_data()
    alerts = detect_changes(data)

    html = "<h1>Supply Tracker</h1>"

    html += "<h2>Alerts</h2>"
    for a in alerts:
        html += f"<p style='color:red'>{a}</p>"

    html += "<h2>Data</h2>"
    for d in data:
        html += f"<p>{d}</p>"

    return html


@app.get("/history")
def get_history():
    db = SessionLocal()
    rows = db.query(History).all()
    db.close()

    return [
        {
            "id": row.id,
            "name": row.name,
            "price": row.price,
            "stock": row.stock,
            "lead_time": row.lead_time,
            "timestamp": row.timestamp,
        }
        for row in rows
    ]


@app.get("/chart", response_class=HTMLResponse)
def chart():
    db = SessionLocal()
    data = db.query(History).filter_by(name="STM32").all()
    db.close()

    prices = [d.price for d in data]
    times = [d.timestamp for d in data]

    html = f"""
    <html>
    <head>
        <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    </head>
    <body>
        <h1>STM32 Price Chart</h1>
        <canvas id="chart"></canvas>

        <script>
        const ctx = document.getElementById('chart');

        new Chart(ctx, {{
            type: 'line',
            data: {{
                labels: {times},
                datasets: [{{
                    label: 'Price',
                    data: {prices},
                    borderWidth: 2
                }}]
            }}
        }});
        </script>
    </body>
    </html>
    """

    return html
