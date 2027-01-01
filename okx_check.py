import json, os, requests
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

REST = "https://www.okx.com/api/v5/public/instruments"
ARCHIVO = "conocidos.json"
EXCLUIR = ("XPERP", "X-PERP", "PERP", "SWAP")
TZ = ZoneInfo("Europe/Madrid")
TOKEN = os.environ.get("TG_TOKEN")
CHAT = os.environ.get("TG_CHAT_ID")


def es_objetivo(i):
    iid = i.get("instId", "").upper()
    fam = i.get("instFamily", "").upper()
    if not iid.startswith("BTC-USD"):
        return False
    if any(x in f"{iid} {fam}" for x in EXCLUIR):
        return False
    return "UM" in iid or "UM" in fam


def fecha(ms):
    if not ms:
        return "-"
    dt = datetime.fromtimestamp(int(ms) / 1000, timezone.utc)
    loc = dt.astimezone(TZ)
    return f"{dt:%Y-%m-%d %H:%M} UTC ({loc:%d/%m/%Y %H:%M} hora Valencia)"


def telegram(texto):
    if not TOKEN or not CHAT:
        print("Faltan credenciales de Telegram")
        return
    requests.post(
        f"https://api.telegram.org/bot{TOKEN}/sendMessage",
        data={"chat_id": CHAT, "text": texto},
        timeout=10,
    )


r = requests.get(REST, params={"instType": "FUTURES"}, timeout=15).json()
actuales = {i["instId"]: i for i in r["data"] if es_objetivo(i)}

primera = not os.path.exists(ARCHIVO)
previos = set() if primera else set(json.load(open(ARCHIVO)))

for iid in sorted(set(actuales) - previos):
    if primera:
        continue
    i = actuales[iid]
    telegram(
        "🚨 NUEVO FUTURO OKX\n"
        f"Contrato: {iid}\n"
        f"Estado: {i.get('state')}\n"
        f"Lista: {fecha(i.get('listTime'))}\n"
        f"Vence: {fecha(i.get('expTime'))}"
    )
    print("Nuevo:", iid)

json.dump(sorted(actuales), open(ARCHIVO, "w"), indent=2)
print("Contratos vigilados:", sorted(actuales))

if primera:
    ordenados = sorted(
        actuales.values(),
        key=lambda i: int(i.get("expTime") or 0),
        reverse=True,
    )
    lineas = []
    for i in ordenados:
        exp = i.get("expTime")
        if exp:
            dt = datetime.fromtimestamp(int(exp) / 1000, TZ)
            lineas.append(f"• {i['instId']} → vence {dt:%d/%m/%Y}")
        else:
            lineas.append(f"• {i['instId']} → sin fecha")
    telegram(
        "✅ Monitor OKX iniciado\n"
        f"Contratos actuales ({len(ordenados)}):\n"
        + "\n".join(lineas)
    )
