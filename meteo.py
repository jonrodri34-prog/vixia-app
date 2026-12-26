import json
import time
from urllib.request import urlopen

ZONAS = {
    "O Vao (Vigo)": 10514,
    "Moaña": 14001,
    "Nerga (Cangas)": 10906,
    "Ancoradouro (Bueu)": 10905,
    "Ría de Aldán": 10905,
    "Ribeira": 10049,
    "Praia América": 10169,
    "O Grove": 19069,
    "Illas Cíes": 10125,
    "Corrubedo": 10049,
    "Panxón": 10169,
    "Vilagarcía de Arousa": 10085,
    "Boiro": 10085,
    "Ría de Muros e Noia": 10510,
    "A Illa de Arousa": 10085,
}

ids = ",".join(str(i) for i in sorted(set(ZONAS.values())))
URL = "https://servizos.meteogalicia.gal/mgrss/observacion/ultimos10minEstacionsMeteo.action?idEst=" + ids

PUBLICADO = "https://jonrodri34-prog.github.io/vixia-app/meteo.json"


def descargar(url):
    with urlopen(url, timeout=20) as respuesta:
        return json.load(respuesta)


# Si MeteoGalicia no responde, se intenta 3 veces. Si sigue fallando, se
# conserva el ultimo meteo.json publicado: lleva su hora y la app avisa si es viejo.
datos = None
for intento in range(1, 4):
    try:
        datos = descargar(URL)
        datos["listUltimos10min"][0]
        break
    except Exception as error:
        datos = None
        print("Intento", intento, "fallido:", type(error).__name__)
        if intento < 3:
            time.sleep(5)

if datos is None:
    with open("meteo.json", "w", encoding="utf-8") as f:
        json.dump(descargar(PUBLICADO), f, ensure_ascii=False, indent=2)
    print("Se conserva el ultimo tiempo publicado")
    raise SystemExit

estaciones = {}
for estacion in datos["listUltimos10min"]:
    estaciones[estacion["idEstacion"]] = estacion


def valor(estacion, codigo):
    for medida in estacion["listaMedidas"]:
        if medida["codigoParametro"] == codigo and medida["valor"] != -9999:
            return medida["valor"]
    return None


lista = []
for zona, numero in ZONAS.items():
    if numero in estaciones:
        e = estaciones[numero]
        lista.append({
            "zona": zona,
            "estacion": e["estacion"],
            "hora_utc": e["instanteLecturaUTC"] + "Z",
            "temp": valor(e, "TA_AVG_1.5m"),
            "humedad": valor(e, "HR_AVG_1.5m"),
            "viento": valor(e, "VV_AVG_10m"),
            "dir_viento": valor(e, "DV_AVG_10m"),
            "lluvia": valor(e, "PP_SUM_1.5m"),
        })

with open("meteo.json", "w", encoding="utf-8") as f:
    json.dump(lista, f, ensure_ascii=False, indent=2)

print("Zonas guardadas:", len(lista))
