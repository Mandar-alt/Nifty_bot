from flask import Flask, request, jsonify
import requests
import pandas as pd
import datetime
import pytz
import math

app = Flask(__name__)

# ========= YOUR DHAN DETAILS =========
DHAN_CLIENT_ID = "PASTE_YOUR_CLIENT_ID"
DHAN_ACCESS_TOKEN = "PASTE_YOUR_ACCESS_TOKEN"

LOT_SIZE = 50
PRODUCT_TYPE = "INTRADAY"
# ======================================

HEADERS = {
    "access-token": DHAN_ACCESS_TOKEN,
    "Content-Type": "application/json"
}

print("Loading instrument master...")
instrument_url = "https://images.dhan.co/api-data/api-scrip-master.csv"
instruments = pd.read_csv(instrument_url)
print("Instrument master loaded.")

def get_nifty_spot():
    url = "https://api.dhan.co/marketfeed/ltp"
    payload = {
        "securityId": "13",
        "exchangeSegment": "IDX_I"
    }

    r = requests.post(url, headers=HEADERS, json=payload)
    return float(r.json()["data"]["lastPrice"])

def get_atm_strike(spot):
    return int(round(spot / 50) * 50)

def get_weekly_expiry():
    today = datetime.date.today()
    days_ahead = 3 - today.weekday()
    if days_ahead < 0:
        days_ahead += 7
    expiry = today + datetime.timedelta(days=days_ahead)
    return expiry.strftime("%Y-%m-%d")

def get_security_id(strike, expiry, option_type):

    filtered = instruments[
        (instruments['SEM_TRADING_SYMBOL'].str.contains("NIFTY")) &
        (instruments['SEM_STRIKE_PRICE'] == strike) &
        (instruments['SEM_EXPIRY_DATE'] == expiry) &
        (instruments['SEM_OPTION_TYPE'] == option_type) &
        (instruments['SEM_EXM_EXCH_ID'] == "NSE")
    ]

    if filtered.empty:
        raise Exception(f"No contract found for {strike} {option_type}")

    return str(filtered.iloc[0]['SEM_SMST_SECURITY_ID'])

def place_order(security_id):

    url = "https://api.dhan.co/orders"

    payload = {
        "transactionType": "BUY",
        "exchangeSegment": "NSE_FNO",
        "productType": PRODUCT_TYPE,
        "orderType": "MARKET",
        "securityId": security_id,
        "quantity": LOT_SIZE
    }

    r = requests.post(url, headers=HEADERS, json=payload)
    return r.json()

def execute_straddle():

    spot = get_nifty_spot()
    print("Spot:", spot)

    strike = get_atm_strike(spot)
    print("ATM:", strike)

    expiry = get_weekly_expiry()
    print("Expiry:", expiry)

    ce_id = get_security_id(strike, expiry, "CE")
    pe_id = get_security_id(strike, expiry, "PE")

    print("Placing CE...")
    ce = place_order(ce_id)
    print("CE:", ce)

    print("Placing PE...")
    pe = place_order(pe_id)
    print("PE:", pe)

    return {"CE": ce, "PE": pe}

@app.route("/webhook", methods=["POST"])
def webhook():
    try:
        result = execute_straddle()
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/")
def home():
    return "NIFTY 50 Straddle Bot Running"

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
