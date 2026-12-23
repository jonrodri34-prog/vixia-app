import json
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
}

ids = ",".join(str(i) for i in sorted(set(ZONAS.values())))
URL = "https://servizos.meteogalicia.gal/mgrss/observacion/ultimos10minEstacionsMeteo.action?idEst=" + ids

with urlopen(URL, timeout=30) as respuesta:
    datos = json.load(respuesta)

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
