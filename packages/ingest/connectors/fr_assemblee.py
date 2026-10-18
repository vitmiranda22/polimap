"""France's Assemblée nationale recorded votes (scrutins publics) for the 16th
and 17th legislatures (2022 onward), from data.assemblee-nationale.fr open
data. Deputies are keyed by their Assemblée ID (PA1234 -> "1234"), which
Wikidata records as P4123."""
import io
import json
import zipfile
from datetime import date

import httpx

BASE = "https://data.assemblee-nationale.fr/static/openData/repository"
WIKIDATA_PROP = "P4123"
LEGISLATURES = {16: (date(2022, 6, 28), date(2024, 6, 9)), 17: (date(2024, 7, 18), None)}
_ACTORS = f"{BASE}/17/amo/tous_acteurs_mandats_organes_xi_legislature/AMO30_tous_acteurs_tous_mandats_tous_organes_historique.json.zip"
_POSITIONS = {"pours": "yes", "contres": "no", "abstentions": "abstain"}


def _zip(url: str) -> zipfile.ZipFile:
    r = httpx.get(url, timeout=600.0, follow_redirects=True)
    r.raise_for_status()
    return zipfile.ZipFile(io.BytesIO(r.content))


def _as_list(x) -> list:
    return x if isinstance(x, list) else [x] if x else []


def fetch_all() -> tuple[list[dict], list[dict]]:
    actors, groups = {}, {}
    z = _zip(_ACTORS)
    for name in z.namelist():
        if "/acteur/" in name:
            a = json.loads(z.read(name))["acteur"]
            ident = a["etatCivil"]["ident"]
            born = (a["etatCivil"].get("infoNaissance") or {}).get("dateNais")
            actors[a["uid"]["#text"] if isinstance(a["uid"], dict) else a["uid"]] = (
                f"{ident['prenom']} {ident['nom']}", date.fromisoformat(born) if isinstance(born, str) else None)
        elif "/organe/" in name:
            o = json.loads(z.read(name))["organe"]
            groups[o["uid"]] = o.get("libelleAbrege") or o.get("libelle")

    events, casts = [], []
    for legislature in LEGISLATURES:
        z = _zip(f"{BASE}/{legislature}/loi/scrutins/Scrutins.json.zip")
        for name in z.namelist():
            if not name.endswith(".json"):
                continue
            s = json.loads(z.read(name))["scrutin"]
            events.append({"id": s["uid"], "date": date.fromisoformat(s["dateScrutin"]),
                           "question": (s.get("typeVote") or {}).get("libelleTypeVote"),
                           "description": s.get("titre"),
                           "result": {"adopté": "Adopted", "rejeté": "Rejected"}.get((s.get("sort") or {}).get("code"))})
            for g in _as_list(s["ventilationVotes"]["organe"]["groupes"]["groupe"]):
                nominal = (g.get("vote") or {}).get("decompteNominatif") or {}
                for key, option in _POSITIONS.items():
                    for v in _as_list((nominal.get(key) or {}).get("votant")):
                        actor = v["acteurRef"]
                        name_, born = actors.get(actor, (actor, None))
                        casts.append({"event_id": s["uid"], "member_id": actor.removeprefix("PA"), "option": option,
                                      "name": name_, "birth_date": born, "party": groups.get(g["organeRef"])})
    return events, casts
