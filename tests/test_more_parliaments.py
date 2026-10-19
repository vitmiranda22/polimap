import xml.etree.ElementTree as ET
from datetime import date

from packages.ingest.connectors import ar_diputados, au_reps, cl_camara, mx_diputados, nl_tweede_kamer, se_riksdag
from packages.ingest.connectors.it_camera import member_number


def test_se_parse_vote_keeps_the_decision_only() -> None:
    row = {"rm": "2023/24", "beteckning": "AU10", "punkt": "1", "votering_id": "V1", "intressent_id": "042",
           "fornamn": "Hans", "efternamn": "Ekström", "parti": "S", "datum": None, "avser": "sakfrågan"}
    data = {"dokvotering": {"votering": [
        {**row, "rost": "Nej"},
        {**row, "intressent_id": "043", "parti": "M", "rost": "Ja", "datum": "2024-06-18"},
        {**row, "intressent_id": "044", "rost": "Frånvarande", "datum": "2024-06-18"},
        {**row, "intressent_id": "045", "rost": "Ja", "avser": "motiveringen"},  # a vote on the reasoning
        {**row, "intressent_id": "046", "parti": "-", "rost": "Avstår", "datum": "2024-06-18"},  # an independent
    ]}}
    event, casts = se_riksdag.parse_vote(data)
    assert event["date"] == date(2024, 6, 18) and event["result"] == "Failed"  # 1 yes, 1 no
    assert [(c["member_id"], c["option"], c["party"]) for c in casts] == [("042", "no", "S"), ("043", "yes", "M"), ("044", "absent", "S"), ("046", "abstain", None)]
    assert se_riksdag.parse_vote({"dokvotering": None}) is None


def test_it_member_number_is_stable_across_legislatures() -> None:
    assert member_number("http://dati.camera.it/ocd/deputato.rdf/d307822_19") == "307822"
    assert member_number("http://dati.camera.it/ocd/deputato.rdf/d307822_18") == "307822"


def test_nl_group_votes_go_to_each_seated_member() -> None:
    seated = [
        {"person": "a", "name": "Ann", "birth_date": None, "party": "VVD", "fraction": "F1"},
        {"person": "b", "name": "Bob", "birth_date": None, "party": "VVD", "fraction": "F1"},
        {"person": "c", "name": "Cas", "birth_date": None, "party": "SP", "fraction": "F2"},
    ]
    votes = [{"Soort": "Voor", "Fractie_Id": "F1", "ActorFractie": "VVD"},
             {"Soort": "Tegen", "Fractie_Id": "F2", "ActorFractie": "SP"},
             {"Soort": "Tegen", "Persoon_Id": "b", "ActorFractie": "VVD"},  # Bob's own roll-call vote beats his group's
             {"Soort": "Voor", "Fractie_Id": "F2", "Vergissing": True}]  # declared a mistake: ignored
    got = {c["member_id"]: c["option"] for c in nl_tweede_kamer.expand({"id": "D1", "votes": votes}, seated)}
    assert got == {"a": "yes", "b": "no", "c": "no"}


def test_cl_party_on_the_day_and_vote_parsing() -> None:
    parties = [(date(2018, 3, 11), date(2019, 4, 16), "PRO"), (date(2019, 4, 17), date(2019, 9, 26), "IND"),
               (date(2019, 9, 27), None, "PC")]
    assert cl_camara.party_on(parties, date(2018, 6, 1)) == "PRO"
    assert cl_camara.party_on(parties, date(2019, 6, 1)) is None  # independent
    assert cl_camara.party_on(parties, date(2024, 1, 1)) == "PC"
    xml = """<Votacion xmlns="http://opendata.camara.cl/camaradiputados/v1"><Id>9</Id><Descripcion>Boletín N° 1-05</Descripcion>
      <Fecha>2024-12-18T18:18:27</Fecha><Resultado Valor="1">Aprobado</Resultado><Votos>
      <Voto><Diputado><Id>74</Id><Nombre>Jaime</Nombre><ApellidoPaterno>Naranjo</ApellidoPaterno><ApellidoMaterno>Ortiz</ApellidoMaterno></Diputado>
        <OpcionVoto Valor="1">Afirmativo</OpcionVoto></Voto>
      <Voto><Diputado><Id>75</Id><Nombre>Ana</Nombre></Diputado><OpcionVoto Valor="3">Dispensado</OpcionVoto></Voto></Votos></Votacion>"""
    people = {"74": {"name": "Jaime Naranjo Ortiz", "birth_date": date(1951, 1, 12), "parties": [(date(2018, 3, 11), None, "PS")]}}
    event, casts = cl_camara.parse_vote(ET.fromstring(xml), people)
    assert event["result"] == "Passed" and event["date"] == date(2024, 12, 18)
    assert casts == [{"event_id": "9", "member_id": "74", "option": "yes", "name": "Jaime Naranjo Ortiz", "party": "PS",
                      "birth_date": date(1951, 1, 12)}]


def test_ar_names_and_parse() -> None:
    assert ar_diputados.name("ABDALA DE MATARAZZO Norma Amanda") == "Norma Amanda Abdala De Matarazzo"
    assert ar_diputados.name("DEL CAÑO Nicolás") == "Nicolás Del Caño"
    votes = [{"acta_id": "1", "fecha": "2016-05-04", "titulo": " Expediente 1. ", "resultado": "AFIRMATIVO"}]
    details = [{"acta_id": "1", "diputado_nombre": "KICILLOF Axel", "bloque": "Frente para la Victoria - PJ", "voto": "NEGATIVO"},
               {"acta_id": "2", "diputado_nombre": "X Y", "bloque": "", "voto": "AFIRMATIVO"}]  # vote not in the list
    events, casts = ar_diputados.parse(votes, details)
    assert events[0]["result"] == "Passed" and casts == [
        {"event_id": "1", "member_id": "Axel Kicillof", "option": "no", "name": "Axel Kicillof", "party": "Frente para la Victoria - PJ"}]


def test_mx_page_parsing() -> None:
    html = """<TD class="Estiloparrafoc">Votaciones Dip. | <a href="./curricula.php?dipt=1" class="estilolinks">
        Noel Mata Atilano |</a> </TD>
      <TR><TD bgcolor="#cccccc">7 Septiembre 2021</TD></TR>
      <tr><td>1</td><td>DECRETO POR EL QUE SE EXPIDE LA LEY FEDERAL</td><td>A favor</td></tr>
      <tr><td>2</td><td>DECRETO (EN LO PARTICULAR)</td><td>En contra</td></tr>
      <TR><TD bgcolor="#cccccc">9 Septiembre 2021</TD></TR>
      <tr><td>1</td><td>LEY ORG&Aacute;NICA DE LA ARMADA</td><td>Ausente</td></tr>"""
    name, votes = mx_diputados.parse_votes(html)
    assert name == "Noel Mata Atilano"
    assert votes == [(date(2021, 9, 7), 1, "DECRETO POR EL QUE SE EXPIDE LA LEY FEDERAL", "A favor"),
                     (date(2021, 9, 7), 2, "DECRETO (EN LO PARTICULAR)", "En contra"),
                     (date(2021, 9, 9), 1, "LEY ORGÁNICA DE LA ARMADA", "Ausente")]
    assert mx_diputados.parse_party('<img src="images/pri.webp"  class="header-gp"  alt="">') == "PRI"
    assert mx_diputados.parse_party('<img src="images/encbzdo_65_0.png"><img src="images/pan.png" width="80">') == "PAN"
    assert mx_diputados.parse_party('<img src="images/LogoMorena.jpg" width="80">') == "MORENA"
    assert mx_diputados.parse_votes("<html></html>") == (None, [])


def test_au_parse_division() -> None:
    d = {"id": 7, "date": "2023-02-08", "name": "Bills — Example", "aye_votes": 80, "no_votes": 60, "votes": [
        {"vote": "aye", "member": {"first_name": "Anthony", "last_name": "Albanese", "party": "Australian Labor Party", "person": {"id": 10007}}},
        {"vote": "no", "member": {"first_name": "Peter", "last_name": "Dutton", "party": "Liberal Party", "person": {"id": 10180}}},
        {"vote": "aye", "member": {"first_name": "No", "last_name": "Person"}}]}
    event, casts = au_reps.parse_division(d)
    assert event["result"] == "Passed" and [(c["member_id"], c["option"]) for c in casts] == [("10007", "yes"), ("10180", "no")]


def test_bill_titles_replace_reference_numbers() -> None:
    from packages.ingest.connectors.it_camera import bill_title
    assert bill_title(' BRAGA ed altri: "Istituzione di una Commissione d&apos;inchiesta" (80) ') == "Istituzione di una Commissione d'inchiesta"
    assert bill_title("Conversione in legge del decreto-legge") == "Conversione in legge del decreto-legge"
    assert bill_title(None) is None
    assert cl_camara.bulletin("Boletín N° 17286-05") == "17286-05"
    assert cl_camara.bulletin("Otros") is None


def test_party_vote_parsers() -> None:
    from packages.ingest.connectors import at_nationalrat, pt_assembleia
    assert at_nationalrat.parse_vote("<b>abgelehnt</b><br>Dafür: FPÖ, NEOS, dagegen: ÖVP, SPÖ, GRÜNE") == \
        {"F": "yes", "N": "yes", "V": "no", "S": "no", "G": "no"}
    assert at_nationalrat.parse_vote("angenommen<br>Dafür: V, S, F, G, N. Dagegen: -") == dict.fromkeys("VSFGN", "yes")
    assert at_nationalrat.parse_vote("in dritter Lesung <b>einstimmig</b> angenommen") == "unanimous"
    assert at_nationalrat.parse_vote("wechselnde Mehrheiten (teils einstimmig, teils mehrstimmig (dafür: V, F))") is None
    assert at_nationalrat.parse_vote("Einlangen im Bundesrat") is None
    assert pt_assembleia.parse_detail("A Favor: <I>PSD</I>, <I> CH</I><BR>Contra:<I>PCP</I>, <I>2-Ana Silva (PS)</I><BR>Abstenção: <I>PS</I>") == \
        {"PSD": "yes", "CH": "yes", "PCP": "no", "PS": "abstain"}


def test_dk_member_and_no_dates() -> None:
    from datetime import date as d
    from packages.ingest.connectors import dk_folketing, no_storting
    m = dk_folketing.member({"navn": "Ida Auken", "biografi": "<member><partyShortname>S</partyShortname><born>22-04-1978</born></member>"})
    assert m == {"name": "Ida Auken", "party": "S", "birth_date": d(1978, 4, 22)}
    assert no_storting.ms_date("/Date(-401493600000+0200)/") == d(1957, 4, 12)  # before 1970 (Windows can't use fromtimestamp)


def test_score_series_ignores_the_month_only() -> None:
    from packages.ingest.repository import score_series
    assert score_series("wikidata-estimate-2026-10") == score_series("wikidata-estimate-2026-11") == "wikidata-estimate"
    assert score_series("camara-svd-57") == "camara-svd-57"  # a legislature is its own series
    assert score_series("riksdag-svd-2022") == "riksdag-svd-2022"
