# Prevision por zona para los proximos dias (API MeteoSIX v5 de MeteoGalicia):
# cielo, viento, lluvia y olas (getNumericForecastInfo) y mareas (getTidesInfo).
# Igual que agua.py: se pide una vez al dia y el resto del tiempo se reutiliza
# el prevision.json que ya esta publicado en la web.
import json
import os
from datetime import datetime, timedelta, timezone
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import urlopen

WEB = "https://jonrodri34-prog.github.io/vixia-app/prevision.json"
API = "https://servizos.meteogalicia.gal/apiv5/"
HORA_MODELOS = 13        # hora UTC a la que ya han terminado los modelos del dia
ESPERA_FALLO = 3         # horas de espera antes de repetir una peticion fallida
DIAS = 3                 # hoy, manana y pasado

# Los mismos puntos que agua.py (en el mar, frente a cada zona): longitud, latitud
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
VARIABLES = "sky_state,wind,precipitation_amount,significative_wave_height,mean_wave_direction"
NOMBRES = {"sky_state": "cielo", "precipitation_amount": "lluvia",
           "significative_wave_height": "ola", "mean_wave_direction": "dir_ola"}


def leer_publicado():
    try:
        with urlopen(WEB + "?t=" + str(int(datetime.now().timestamp())), timeout=30) as r:
            return json.load(r)
    except HTTPError as e:
        if e.code == 404:
            return {}        # todavia no existe
        raise


def pedir(operacion, clave, inicio, fin, variables=None):
    parametros = {
        "coords": ";".join(f"{lon},{lat}" for lon, lat in ZONAS.values()),
        "startTime": inicio, "endTime": fin,
        "lang": "es", "tz": "UTC", "format": "application/json", "API_KEY": clave,
    }
    if variables:
        parametros["variables"] = variables
    with urlopen(API + operacion + "?" + urlencode(parametros), timeout=90) as r:
        datos = json.load(r)
    if "features" not in datos:
        codigo = datos.get("exception", {}).get("code", "?")
        raise RuntimeError(operacion + ": la API ha devuelto el error " + str(codigo))
    return datos["features"]


def convertir_tiempo(punto, unidades):
    horas = {}
    for dia in punto["properties"].get("days") or []:
        for variable in dia.get("variables") or []:
            nombre = variable.get("name")
            if nombre == "wind":
                unidades["viento"] = variable.get("moduleUnits") or unidades.get("viento")
            elif nombre in ("precipitation_amount", "significative_wave_height"):
                unidades[NOMBRES[nombre]] = variable.get("units") or unidades.get(NOMBRES[nombre])
            for v in variable.get("values") or []:
                h = horas.setdefault(v["timeInstant"], {"h": v["timeInstant"]})
                if nombre == "wind":
                    if v.get("moduleValue") is not None:
                        h["viento"] = round(v["moduleValue"], 1)
                        h["dir"] = v.get("directionValue")
                elif nombre in NOMBRES and v.get("value") is not None:
                    h[NOMBRES[nombre]] = v["value"] if nombre == "sky_state" else round(v["value"], 2)
    return [horas[k] for k in sorted(horas)]


def convertir_mareas(punto):
    mareas, curva = [], []
    for dia in punto["properties"].get("days") or []:
        for variable in dia.get("variables") or []:
            for m in variable.get("summary") or []:
                estado = (m.get("state") or "").lower()
                tipo = "pleamar" if ("high" in estado or "plea" in estado or "alta" in estado) else "bajamar"
                mareas.append({"h": m["timeInstant"], "tipo": tipo, "altura": m.get("height")})
            for v in variable.get("values") or []:
                if v.get("height") is not None:
                    curva.append([v["timeInstant"], round(v["height"], 2)])
    puerto = (punto["properties"].get("port") or {}).get("name")
    return mareas, curva, puerto


ahora = datetime.now(timezone.utc)
dia_modelo = str((ahora - timedelta(hours=HORA_MODELOS)).date())
prevision = leer_publicado()

toca = prevision.get("dia_modelo") != dia_modelo
# si se ha añadido o quitado una zona, se vuelve a pedir aunque ya se tenga la del dia
if [z.get("zona") for z in prevision.get("zonas", [])] != list(ZONAS):
    toca = True
if "fallo" in prevision and ahora - datetime.fromisoformat(prevision["fallo"]) < timedelta(hours=ESPERA_FALLO):
    toca = False

if toca:
    try:
        clave = os.environ["METEOSIX_KEY"]
        hoy = ahora.date()
        inicio = f"{hoy}T00:00:00"
        fin = f"{hoy + timedelta(days=DIAS - 1)}T23:00:00"
        unidades = {}
        try:
            tiempo = pedir("getNumericForecastInfo", clave, inicio, fin, VARIABLES)
        except Exception as e:
            # Si las olas no existen para algun punto y la API rechaza la peticion, se pide sin olas
            print("Sin olas:", type(e).__name__, e if isinstance(e, RuntimeError) else "")
            tiempo = pedir("getNumericForecastInfo", clave, inicio, fin, "sky_state,wind,precipitation_amount")
        try:
            mareas = pedir("getTidesInfo", clave, inicio, fin)
        except Exception as e:
            print("Sin mareas:", type(e).__name__, e if isinstance(e, RuntimeError) else "")
            mareas = [None] * len(ZONAS)
        zonas = []
        for zona, pt, pm in zip(ZONAS, tiempo, mareas):
            m, c, puerto = convertir_mareas(pm) if pm else ([], [], None)
            zonas.append({"zona": zona, "horas": convertir_tiempo(pt, unidades),
                          "mareas": m, "curva_marea": c, "puerto": puerto})
        if not any(z["horas"] for z in zonas):
            raise RuntimeError("respuesta sin datos")
        prevision = {"dia_modelo": dia_modelo, "pedido": ahora.isoformat(timespec="seconds"),
                     "unidades": unidades, "zonas": zonas}
        print("Peticion nueva. Unidades:", unidades)
        for z in zonas:
            print(z["zona"], "|", len(z["horas"]), "horas |", len(z["mareas"]), "mareas |", z["puerto"],
                  "| olas:", sum(1 for h in z["horas"] if "ola" in h))
    except Exception as e:
        # Se conserva lo anterior. No imprimimos la direccion: lleva la clave.
        prevision["fallo"] = ahora.isoformat(timespec="seconds")
        print("No se ha podido pedir la prevision:", type(e).__name__, getattr(e, "code", ""),
              e if isinstance(e, RuntimeError) else "")
else:
    print("Se reutiliza lo pedido el", prevision.get("pedido"))

with open("prevision.json", "w", encoding="utf-8") as f:
    json.dump(prevision, f, ensure_ascii=False, separators=(",", ":"))
