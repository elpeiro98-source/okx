import asyncio, json, socket, requests, websockets
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

REST = "https://www.okx.com/api/v5/public/instruments"
WS_URLS = [
    "wss://ws.okx.com/ws/v5/public",
    "wss://ws.okx.com:8443/ws/v5/public",
    "wss://wsaws.okx.com:8443/ws/v5/public",
]
POLL_SECONDS = 30
TZ_LOCAL = ZoneInfo("Europe/Madrid")

SOLO_UM = True
EXCLUIR = ("XPERP", "X-PERP", "PERP", "SWAP")

conocidos = set()


def es_objetivo(i):
    iid = i.get("instId", "").upper()
    fam = i.get("instFamily", "").upper()
    texto = f"{iid} {fam}"
    if not iid.startswith("BTC-USD"):
        return False
    if any(x in texto for x in EXCLUIR):
        return False
    if SOLO_UM:
        return "UM" in iid or "UM" in fam
    return True


def fecha(ms):
    if not ms:
        return "-"
    dt = datetime.fromtimestamp(int(ms) / 1000, timezone.utc)
    loc = dt.astimezone(TZ_LOCAL)
    return f"{dt:%Y-%m-%d %H:%M} UTC ({loc:%d/%m/%Y %H:%M} hora Valencia)"


def cargar_todos():
    r = requests.get(REST, params={"instType": "FUTURES"}, timeout=15).json()
    return r["data"]


def cargar():
    return {i["instId"]: i for i in cargar_todos() if es_objetivo(i)}


def alerta(inst):
    print(
        "\a\n==============================\n"
        f"NUEVO FUTURO: {inst['instId']}\n"
        f"  familia: {inst.get('instFamily')}\n"
        f"  estado : {inst.get('state')}\n"
        f"  lista  : {fecha(inst.get('listTime'))}\n"
        f"  vence  : {fecha(inst.get('expTime'))}\n"
        "==============================",
        flush=True,
    )


async def sondeo_rest():
    while True:
        try:
            actuales = await asyncio.to_thread(cargar)
            for iid, inst in actuales.items():
                if iid not in conocidos:
                    conocidos.add(iid)
                    alerta(inst)
        except Exception as e:
            print("Error REST:", e, flush=True)
        await asyncio.sleep(POLL_SECONDS)


async def ws_loop():
    idx = 0
    while True:
        url = WS_URLS[idx % len(WS_URLS)]
        try:
            async with websockets.connect(
                url, open_timeout=15, ping_interval=20, family=socket.AF_INET
            ) as ws:
                await ws.send(json.dumps({
                    "op": "subscribe",
                    "args": [{"channel": "instruments", "instType": "FUTURES"}],
                }))
                async for msg in ws:
                    d = json.loads(msg)
                    for i in d.get("data", []):
                        if es_objetivo(i) and i["instId"] not in conocidos:
                            conocidos.add(i["instId"])
                            alerta(i)
        except Exception:
            idx += 1
            await asyncio.sleep(5)


async def main():
    todos = cargar_todos()
    inicial = {i["instId"]: i for i in todos if es_objetivo(i)}
    conocidos.update(inicial.keys())
    print("\nDetectado:", flush=True)
    for iid in sorted(inicial):
        print(f"  {iid} vence {fecha(inicial[iid].get('expTime'))}", flush=True)
    if not inicial:
        print("  (ningún contrato coincide con el filtro)", flush=True)
    await asyncio.gather(sondeo_rest(), ws_loop())


try:
    asyncio.run(main())
except KeyboardInterrupt:
    print("\n\n──────────────────────────────────────────")
    print("  Monitor finalizado correctamente.")
    print("  Hasta pronto.")
    print("──────────────────────────────────────────\n")