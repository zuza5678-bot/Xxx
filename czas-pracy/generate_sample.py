"""Generuje przykładowe dane (listopad 2026) do data.json. Osoby i godziny są fikcyjne."""
import json, datetime as dt

HOL = {dt.date(2026, 11, 1), dt.date(2026, 11, 11)}
emps = [
    {"id": "e1", "name": "Anna Kowalska", "position": "Specjalistka ds. kadr", "etat": 1, "start": "07:00", "salary": 6800},
    {"id": "e2", "name": "Marek Nowak", "position": "Magazynier", "etat": 1, "start": "06:00", "salary": 5200},
    {"id": "e3", "name": "Piotr Wiśniewski", "position": "Operator wózka", "etat": 1, "start": "14:00", "salary": 5400},
    {"id": "e4", "name": "Ewa Zielińska", "position": "Asystentka biura", "etat": 0.5, "start": "08:00", "salary": 3000},
]
E = {e["id"]: {} for e in emps}
def add(eid, d, t="P", od="", do="", p=0):
    E[eid][d.isoformat()] = {"t": t, "od": od, "do": do, "p": p}
def hh(start, hours):
    h, m = map(int, start.split(":")); t = (h * 60 + m + int(hours * 60)) % 1440
    return f"{t // 60:02d}:{t % 60:02d}"

for day in range(1, 31):
    d = dt.date(2026, 11, day)
    work = d.weekday() < 5 and d not in HOL
    if not work:
        continue
    # Anna: biuro, 2 dni urlopu
    if day in (19, 20): add("e1", d, "UW")
    elif day == 27: add("e1", d, "P", "07:00", "17:00")
    else: add("e1", d, "P", "07:00", "15:00")
    # Marek: tydzień 16-20 na nocce 22-06, w tym dwie zmiany 10 h
    if 16 <= day <= 20:
        add("e2", d, "P", "22:00", "08:00" if day in (18, 19) else "06:00")
    elif day == 23: add("e2", d, "UŻ")
    else: add("e2", d, "P", "06:00", "14:00")
    # Piotr: druga zmiana, nadgodziny, krótki odpoczynek 9-10.11
    if day == 9: add("e3", d, "P", "14:00", "23:00")
    elif day == 10: add("e3", d, "P", "08:00", "16:00")
    elif day in (24, 25): add("e3", d, "P", "14:00", "00:00")
    else: add("e3", d, "P", "14:00", "22:00")
    # Ewa: pół etatu, L4 12-13.11
    if day in (12, 13): add("e4", d, "L4")
    else: add("e4", d, "P", "08:00", "12:00")
# Piotr: praca w sobotę 14.11 i w niedzielę 29.11
add("e3", dt.date(2026, 11, 14), "P", "06:00", "12:00")
add("e3", dt.date(2026, 11, 29), "P", "06:00", "10:00")
add("e3", dt.date(2026, 11, 12), "WN")  # wolne za niedzielę (przykład oznaczenia)

data = {"version": 1, "sample": True,
        "settings": {"nightStart": 22, "minWage": 4806, "period": 1},
        "employees": emps, "entries": E}
json.dump(data, open("data.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("ok")
