"""Generise dva JSON skupa podataka (kompanija sa odeljenjima, timovima i zaposlenima).

    python generate_organization.py

* organization_acyclic.json: ugnezdeno stablo (aciklican graf), 277 cvorova.
* organization_cyclic.json: isto stablo, ali svaki objekat ima "@id", a zaposleni,
  timovi i odeljenja referenciraju roditelje i sefove, pa graf ima cikluse.
"""
import json
import random
from pathlib import Path

FIRST_NAMES = ["Ana", "Marko", "Jelena", "Nikola", "Ivana", "Stefan", "Milica", "Luka",
               "Teodora", "Petar", "Sara", "Filip", "Maja", "Vuk", "Katarina", "Danilo"]
LAST_NAMES = ["Jovanovic", "Petrovic", "Nikolic", "Markovic", "Djordjevic", "Stojanovic",
              "Ilic", "Pavlovic", "Kovacevic", "Popovic", "Milenkovic", "Savic"]
DEPARTMENTS = ["Engineering", "Sales", "Marketing", "Finance", "Support", "Research"]
TEAM_NAMES = ["Alpha", "Beta", "Gamma", "Delta", "Epsilon"]
DEPARTMENTS_COUNT, TEAMS_PER_DEPARTMENT, MEMBERS_PER_TEAM = 6, 5, 8


def build(cyclic: bool) -> dict:
    rnd = random.Random(42)
    company = {"Name": "Acme Technologies", "Founded": "1998-05-12", "Active": True}
    if cyclic:
        company["@id"] = "company"
    company["departments"] = []

    for d in range(1, DEPARTMENTS_COUNT + 1):
        department = {}
        if cyclic:
            department["@id"] = f"dept-{d}"
            department["company"] = "company"
        department["Name"] = DEPARTMENTS[d - 1]
        department["Budget"] = round(rnd.uniform(200000, 2000000), 2)
        department["teams"] = []
        company["departments"].append(department)

        for t in range(1, TEAMS_PER_DEPARTMENT + 1):
            team = {}
            if cyclic:
                team["@id"] = f"team-{d}-{t}"
                team["department"] = f"dept-{d}"
                team["lead"] = f"emp-{d}-{t}-1"
            team["Name"] = f"{DEPARTMENTS[d - 1]} {TEAM_NAMES[t - 1]}"
            team["Floor"] = rnd.randint(1, 8)
            team["members"] = []
            department["teams"].append(team)

            for e in range(1, MEMBERS_PER_TEAM + 1):
                first, last = rnd.choice(FIRST_NAMES), rnd.choice(LAST_NAMES)
                employee = {}
                if cyclic:
                    employee["@id"] = f"emp-{d}-{t}-{e}"
                    employee["team"] = f"team-{d}-{t}"
                    if e > 1:
                        employee["manager"] = f"emp-{d}-{t}-1"
                employee["Name"] = f"{first} {last}"
                employee["Age"] = rnd.randint(22, 60)
                employee["Salary"] = round(rnd.uniform(900, 6000), 2)
                employee["Hired"] = f"{rnd.randint(2008, 2024)}-{rnd.randint(1, 12):02d}-{rnd.randint(1, 28):02d}"
                employee["Email"] = f"{first.lower()}.{last.lower()}{d}{t}{e}@acme.example"
                team["members"].append(employee)
    return company


if __name__ == "__main__":
    folder = Path(__file__).parent
    for name, cyclic in (("organization_acyclic.json", False), ("organization_cyclic.json", True)):
        with open(folder / name, "w", encoding="utf-8") as file:
            json.dump(build(cyclic), file, indent=2)
        print("napisano:", name)
