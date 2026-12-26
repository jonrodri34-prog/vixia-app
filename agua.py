# Temperatura prevista del agua (API MeteoSIX de MeteoGalicia).
# Los modelos se calculan una vez al dia: pedimos una vez al dia y el resto
# del tiempo reutilizamos el agua.json que ya esta publicado en la web.
import json
import os
from datetime import datetime, timedelta, timezone
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import urlopen

WEB = "https://jonrodri34-prog.github.io/vixia-app/agua.json"
API = "https://servizos.meteogalicia.gal/apiv5/getNumericForecastInfo"
HORA_MODELOS = 13        # hora UTC a la que ya han terminado los modelos del dia
ESPERA_FALLO = 3         # horas de espera antes de repetir una peticion fallida

# Puntos aproximados en el mar, frente a cada zona: longitud, latitud
ZONAS = {
    "O Vao (Vigo)": (-8.800, 42.199),
    "Moaña": (-8.735, 42.270),
    "Nerga (Cangas)": (-8.835, 42.252),
    "Ancoradouro (Bueu)": (-8.827, 42.336),
    "Ría de Aldán": (-8.823, 42.290),
    "Ribeira": (-8.980, 42.550),
    "Praia América": (-8.825, 42.130),
    "O Grove": (-8.860, 42.500),
    "Illas Cíes": (-8.895, 42.225),
    "Corrubedo": (-9.066, 42.567),
    "Panxón": (-8.8235, 42.139),
    "Vilagarcía de Arousa": (-8.7952, 42.5873),
    "Boiro": (-8.9206, 42.5956),
    "Ría de Muros e Noia": (-8.9686, 42.7874),
    "A Illa de Arousa": (-8.8932, 42.5435),
}


def leer_publicado():
    try:
        with urlopen(WEB + "?t=" + str(int(datetime.now().timestamp())), timeout=30) as r:
            return json.load(r)
    except HTTPError as e:
        if e.code == 404:
            return {}        # todavia no existe
        raise


def pedir(clave):
    parametros = {
        "coords": ";".join(f"{lon},{lat}" for lon, lat in ZONAS.values()),
        "variables": "sea_water_temperature",
        "lang": "es",
        "tz": "UTC",
        "API_KEY": clave,
    }
    with urlopen(API + "?" + urlencode(parametros), timeout=60) as r:
        datos = json.load(r)
    if "features" not in datos:
        codigo = datos.get("exception", {}).get("code", "?")
        raise RuntimeError("la API ha devuelto el error " + str(codigo))
    return datos


def convertir(datos):
    zonas = []
    for zona, punto in zip(ZONAS, datos["features"]):
        horas = []
        modelos = set()
        for dia in punto["properties"].get("days") or []:
            for variable in dia.get("variables") or []:
                for v in variable.get("values") or []:
                    if v["value"] is not None:
                        horas.append({"hora": v["timeInstant"], "temp": round(v["value"], 1)})
                        modelos.add(f"{variable.get('model')} {variable.get('grid')}")
        zonas.append({"zona": zona, "modelo": ", ".join(sorted(modelos)), "horas": horas})
    return zonas


ahora = datetime.now(timezone.utc)
dia_modelo = str((ahora - timedelta(hours=HORA_MODELOS)).date())
agua = leer_publicado()

toca = agua.get("dia_modelo") != dia_modelo
# si se ha añadido o quitado una zona, se vuelve a pedir aunque ya se tenga la del dia
if [z.get("zona") for z in agua.get("zonas", [])] != list(ZONAS):
    toca = True
if "fallo" in agua and ahora - datetime.fromisoformat(agua["fallo"]) < timedelta(hours=ESPERA_FALLO):
    toca = False

if toca:
    try:
        zonas = convertir(pedir(os.environ["METEOSIX_KEY"]))
        if not any(z["horas"] for z in zonas):
            raise RuntimeError("respuesta sin temperaturas")
        agua = {"dia_modelo": dia_modelo, "pedido": ahora.isoformat(timespec="seconds"), "zonas": zonas}
        print("Peticion nueva")
        for z in zonas:
            print(z["zona"], "|", z["modelo"] or "SIN DATOS", "|", len(z["horas"]), "horas |",
                  z["horas"][0]["temp"] if z["horas"] else "-")
    except Exception as e:
        # Se conserva lo anterior. No imprimimos la direccion: lleva la clave.
        agua["fallo"] = ahora.isoformat(timespec="seconds")
        print("No se ha podido pedir el agua:", type(e).__name__, getattr(e, "code", ""),
              e if isinstance(e, RuntimeError) else "")
else:
    print("Se reutiliza lo pedido el", agua.get("pedido"))

with open("agua.json", "w", encoding="utf-8") as f:
    json.dump(agua, f, ensure_ascii=False, indent=1)
