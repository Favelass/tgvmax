#!/usr/bin/env python3
"""Génère site/index.html : board statique des places Max du moment, à partir
de la dernière capture CSV. Réutilise la logique de alert.py (dédup incluse).
Déployé sur GitHub Pages par .github/workflows/pages.yml."""
import csv, glob, json, os
import datetime as dt
import alert
import routes
from html import escape

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.join(HERE, "site")


# Observations publiques de matériel par numéro de train. La composition
# de la circulation recherchée reste à confirmer le jour du départ.
PLACEMENT = {
    "5521": {
        "target": "Petite salle · 149, voiture 1 ou 11",
        "condition": "Si le plan de la rame confirme le 149 en seconde, côté couloir.",
        "fallback": "Sinon, viser un couloir en seconde dans la même salle si elle est accessible.",
        "evidence": "Réseau à un niveau observé",
        "source": "https://maxrail.app/rame/505",
        "specific": True,
    },
    "6624": {
        "target": "Salle basse · couloir · duo",
        "condition": "Si la circulation est assurée en Duplex, privilégier la salle basse pour éviter l’escalier.",
        "fallback": "Si le duo n’est pas proposé, garder la salle basse et le couloir.",
        "evidence": "Duplex observé",
        "source": "https://maxrail.app/rame/250",
        "specific": False,
    },
    "6644": {
        "target": "Salle basse · couloir · duo",
        "condition": "Si la circulation est assurée en Duplex, privilégier la salle basse pour éviter l’escalier.",
        "fallback": "Si le duo n’est pas proposé, garder la salle basse et le couloir.",
        "evidence": "Duplex observé",
        "source": "https://maxrail.app/rame/275",
        "specific": False,
    },
}
GENERIC_PLACEMENT = {
    "target": "Couloir en seconde",
    "condition": "Sur une rame à deux niveaux, privilégier la salle basse.",
    "fallback": "Sur une rame à un niveau, regarder le plan pour repérer les petites salles et les accès.",
    "evidence": "Composition à vérifier",
    "specific": False,
}


def recommend_placement(leg):
    train = str(leg["train_no"]).strip()
    return {"train": train, "dep": leg["heure_depart"], "arr": leg["heure_arrivee"],
            **PLACEMENT.get(train, GENERIC_PLACEMENT)}


def metz_paris_journeys(rows):
    directions = (
        ("metz-paris", "Metz → Paris", routes.METZ_MATCH, "intramuros"),
        ("paris-metz", "Paris → Metz", "intramuros", routes.METZ_MATCH),
    )
    for direction, label, origin, destination in directions:
        for date, legs in alert.seg(rows, origin, destination).items():
            by_train = {leg["train_no"]: leg for leg in legs}
            for leg in by_train.values():
                yield {"sens": direction, "route": label, "date": date,
                       "kind": "direct", "l1": leg}


def main():
    files = sorted(glob.glob(os.path.join(HERE, "data", "*T*Z.csv")))
    if not files:
        print("Aucune capture."); return
    rows = alert.load(files[-1])
    capture = rows[0]["capture_dt"] if rows else "?"
    allv = list(alert.build_journeys(rows).values())
    allv = alert.dedup(allv, allv)          # retire les combos dominés
    allv.extend(metz_paris_journeys(rows))
    allv.sort(key=alert.order)

    data = []
    for j in allv:
        legs = [j["l1"], j["l2"]] if j["kind"] == "combo" else [j["l1"]]
        data.append({
            "pastille": alert.pastille(j),
            "route": j["route"] + (f" (via {j['short']})" if j["kind"] == "combo" else ""),
            "sens": j["sens"],
            "kind": j["kind"],
            "date": j["date"],
            "jour": alert.JOURS[dt.date.fromisoformat(j["date"]).weekday()],
            "dep": j["l1"]["heure_depart"],
            "arr": (j["l2"] if j["kind"] == "combo" else j["l1"])["heure_arrivee"],
            "dur": alert.hm(alert.total_min(j)),
            "durationMinutes": alert.total_min(j),
            "placement": [recommend_placement(leg) for leg in legs],
            "lastminute": int(j["l1"]["days_to_dep"]) <= 2,
            "detail": (f"{j['l1']['heure_depart']}→{j['l1']['heure_arrivee']} ({j['l1']['train_no']}) → "
                       f"{j['l2']['heure_depart']}→{j['l2']['heure_arrivee']} ({j['l2']['train_no']}) "
                       f"· corresp {alert.hm(j['gap'])}{' ⚠️ serré' if j['gap'] <= j['buf'] + 10 else ''} via {j['hub']}"
                       if j["kind"] == "combo"
                       else f"train {j['l1']['train_no']}"),
        })

    os.makedirs(SITE, exist_ok=True)
    with open(os.path.join(SITE, "index.html"), "w", encoding="utf-8") as f:
        f.write(HTML.replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("<", r"\u003c"))
                    .replace("__CAPTURE__", escape(capture)))
    print(f"site/index.html généré : {len(data)} trajets (capture {capture})")


HTML = r"""<!doctype html>
<html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>TGVmax · Disponibilités</title>
<style>
:root{color-scheme:light;--bg:#f4f3ee;--paper:#fff;--ink:#172e28;--muted:#52645c;--line:#dbe3da;--accent:#185d45;--tint:#edf5ee}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 system-ui,sans-serif}
a{color:var(--accent);text-underline-offset:3px}button,input,select{font:inherit}
:focus-visible{outline:2px solid #197a5c;outline-offset:3px}
.wrap{width:min(100% - 32px,960px);margin:auto}
header{background:#173b31;color:#f5fbf6;padding:24px 0 32px}
.top{display:flex;justify-content:space-between;align-items:center;gap:12px}
.brand{font-weight:750}.top a{color:inherit}.top a,.meta{font-size:.875rem}
h1{font-size:clamp(2rem,5vw,3.3rem);letter-spacing:-.045em;line-height:1.05;margin:24px 0 8px}
.meta{margin:0;color:#d4e5db}
main{padding:18px 0 50px}
.controls{background:var(--paper);border:1px solid var(--line);border-radius:16px;padding:14px}
.fields{display:grid;grid-template-columns:1.25fr 1fr 1fr auto;align-items:end;gap:10px}
.fields label{display:grid;gap:4px;font-size:.85rem;font-weight:650;min-width:0}
select,input[type=date],button{min-height:44px;border:1px solid #aebfb4;border-radius:8px;background:var(--paper);color:var(--ink);padding:7px 10px;width:100%}
button{cursor:pointer}.toggles{display:flex;flex-wrap:wrap;gap:10px 20px;margin-top:12px}
.toggles label{display:flex;align-items:center;gap:6px;min-height:28px;font-size:.875rem}
input[type=checkbox]{accent-color:var(--accent);width:16px;height:16px;margin:0}
.results{color:var(--muted);font-size:.875rem;margin:14px 0}
.day{margin:0 0 10px;border:1px solid var(--line);border-radius:13px;background:var(--paper)}
.day>summary{cursor:pointer;padding:12px 14px;font-weight:700;line-height:1.6}
.day>summary span:first-child{text-transform:capitalize}
.day-count{float:right;color:var(--muted);font-size:.875rem;font-weight:500}
.day-trips{padding:0 8px}.day-trips .j{margin-bottom:8px}
.j{background:var(--paper);border:1px solid var(--line);border-radius:13px;margin:0 0 9px;padding:13px 15px}
.jhead{display:grid;grid-template-columns:minmax(155px,auto) 1fr auto;gap:12px;align-items:start}
.hours{font-size:1.27rem;font-weight:750;letter-spacing:-.04em;font-variant-numeric:tabular-nums;white-space:nowrap}
.route{margin:0;font-size:1rem}.sub,.duration{color:var(--muted);font-size:.83rem}.duration{white-space:nowrap}
.badges{display:flex;flex-wrap:wrap;gap:6px;margin-top:5px}
.badge{background:var(--tint);border-radius:5px;color:#24513e;font-size:.75rem;padding:2px 6px}
.badge.soon{background:#fff2d6;color:#704b10}
.seat{background:var(--tint);border-radius:8px;padding:8px 10px;margin-top:10px;font-size:.875rem}
.seat summary{cursor:pointer;overflow-wrap:anywhere}.seat summary strong{color:var(--accent)}
.seat ul{padding-left:20px;margin:8px 0}.seat li+li{margin-top:8px}.seat li span{display:block;color:var(--muted)}
.seat-links{margin:8px 0 0}.empty{padding:22px;border:1px solid var(--line);border-radius:12px;background:var(--paper)}
small.note{display:block;color:var(--muted);margin:18px 0 0}
@media(max-width:620px){
 .fields{grid-template-columns:1fr 1fr}.jhead{grid-template-columns:1fr auto;gap:3px 8px}
 .journey-info{grid-row:2;grid-column:1/-1}.j{padding:11px 12px}
}
</style></head>
<body>
<header><div class="wrap"><div class="top"><span class="brand">TGVmax</span><nav aria-label="Outils de placement"><a href="placement.html">Plans de rame</a> · <a href="releve-sieges.html">Relevé des sièges</a></nav></div>
<h1>Disponibilités MAX</h1><p class="meta">Dernière capture <time id="capture">__CAPTURE__</time></p></div></header>
<main class="wrap">
<form class="controls" id="filters" aria-label="Filtrer les trajets">
<div class="fields">
<label>Trajet<select id="route">
<option value="">Tous les trajets</option><option value="metz-lyon">Metz ↔ Lyon</option>
<option value="aller">Metz → Lyon</option><option value="retour">Lyon → Metz</option>
<option value="metz-paris">Metz → Paris</option><option value="paris-metz">Paris → Metz</option>
<option value="other">Liaisons secondaires</option>
</select></label>
<label>Date<select id="date"><option value="">Toutes les dates</option></select></label>
<label>Trier par<select id="sort"><option value="departure">Heure de départ</option><option value="duration">Durée sur la journée</option></select></label>
<button type="reset">Réinitialiser</button>
</div>
<div class="toggles">
<label><input type="checkbox" id="direct"> Direct</label>
<label><input type="checkbox" id="soon"> Départ sous 2 jours</label>
<label><input type="checkbox" id="fast"> Plus rapide que le direct</label>
<label><input type="checkbox" id="seat"> Siège à cibler</label>
</div>
</form>
<p class="results" id="count" role="status"></p>
<div id="list"></div>
<small class="note">Les conseils de placement indiquent une zone ou un siège à viser. La disponibilité du siège se vérifie pendant la réservation.</small>
</main>
<script>
const DATA=__DATA__;
const byId=id=>document.getElementById(id);
const filters=byId("filters");
const list=byId("list");
const dayFormatter=new Intl.DateTimeFormat("fr-FR",{weekday:"long",day:"numeric",month:"long",timeZone:"UTC"});
const parisFormatter=new Intl.DateTimeFormat("fr-FR",{dateStyle:"medium",timeStyle:"short",timeZone:"Europe/Paris"});
const capture=byId("capture");
if(!Number.isNaN(Date.parse(capture.textContent))){
 capture.dateTime=new Date(capture.textContent).toISOString();
 capture.textContent=parisFormatter.format(new Date(capture.dateTime))+" (Paris)";
}
function textElement(tag,className,value){
 const node=document.createElement(tag);
 node.className=className;
 node.textContent=value;
 return node;
}
function placementDetails(segments){
 const details=document.createElement("details");
 details.className="seat";
 const summary=document.createElement("summary");
 const target=document.createElement("strong");
 target.className="seat-summary";
 target.textContent=segments.map(p=>segments.length===1?p.target:"TGV "+p.train+" · "+p.target).join(" / ");
 summary.append(target);
 details.append(summary);
 const list=document.createElement("ul");
 for(const p of segments){
  const item=document.createElement("li");
  const heading=document.createElement("strong");
  heading.textContent="TGV "+p.train+" · "+p.dep+"–"+p.arr;
  const condition=document.createElement("span");
  condition.textContent=p.condition;
  const fallback=document.createElement("span");
  fallback.textContent=p.fallback;
  item.append(heading,condition,fallback);
  if(p.source){
   const evidence=document.createElement("a");
   evidence.href=p.source;
   evidence.textContent=p.evidence+" · historique";
   item.append(evidence);
  }
  list.append(item);
 }
 const links=document.createElement("p");
 links.className="seat-links";
 const composition=document.createElement("a");
 composition.href="https://www.sncf-connect.com/outils/composition-trains";
 composition.textContent="Vérifier la composition le jour J";
 links.append(composition,". Avec « À côté d’un proche », vérifier le siège proposé avant validation.");
 details.append(list,links);
 return details;
}

function matchingJourneys(){
 const direction=byId("route").value;
 const matches=DATA.filter(j=>{
  const mainRoute=j.sens==="aller"||j.sens==="retour";
  const parisRoute=j.sens==="metz-paris"||j.sens==="paris-metz";
  const routeMatches=!direction||(direction==="metz-lyon"&&mainRoute)
   ||(direction==="other"&&!mainRoute&&!parisRoute)||direction===j.sens;
  return routeMatches
   &&(!byId("direct").checked||j.kind==="direct")
   &&(!byId("soon").checked||j.lastminute)
   &&(!byId("fast").checked||j.pastille==="💎")
   &&(!byId("seat").checked||j.placement.some(p=>p.specific));
 });
 const byDuration=byId("sort").value==="duration";
 return matches.sort((a,b)=>a.date.localeCompare(b.date)
  ||(byDuration?a.durationMinutes-b.durationMinutes:0)
  ||a.dep.localeCompare(b.dep)||a.arr.localeCompare(b.arr));
}
function journeyCard(j){
 const card=textElement("article","j","");
 const head=textElement("div","jhead","");
 const info=textElement("div","journey-info","");
 info.append(textElement("h3","route",j.route),textElement("div","sub",j.detail));
 const badges=textElement("div","badges","");
 badges.append(textElement("span","badge",j.kind==="direct"?"Direct":"Correspondance"));
 if(j.lastminute) badges.append(textElement("span","badge soon","≤ 2 jours"));
 if(j.pastille==="💎") badges.append(textElement("span","badge","Plus rapide que le direct"));
 info.append(badges);
 head.append(textElement("div","hours",j.dep+" → "+j.arr),info,textElement("div","duration",j.dur));
 card.append(head,placementDetails(j.placement));
 return card;
}
function render(){
 const matches=matchingJourneys();
 const dateSelect=byId("date");
 const requestedDate=dateSelect.value;
 const byDate=new Map();
 for(const trip of matches){
  if(!byDate.has(trip.date)) byDate.set(trip.date,[]);
  byDate.get(trip.date).push(trip);
 }
 const dateLabel=date=>dayFormatter.format(new Date(date+"T00:00:00Z"));
 const options=document.createDocumentFragment();
 options.append(textElement("option","","Toutes les dates"));
 options.firstChild.value="";
 for(const [date,trips] of byDate){
  const option=textElement("option","",dateLabel(date)+" · "+trips.length);
  option.value=date;
  options.append(option);
 }
 dateSelect.replaceChildren(options);
 const selectedDate=byDate.has(requestedDate)?requestedDate:"";
 dateSelect.value=selectedDate;
 const total=selectedDate?byDate.get(selectedDate).length:matches.length;
 byId("count").textContent=total+" trajet"+(total===1?"":"s")
  +(total===DATA.length?"":" sur "+DATA.length);
 const content=document.createDocumentFragment();
 if(!total){
  content.append(textElement("p","empty",DATA.length
   ?"Aucun trajet avec ces filtres. Modifie la recherche ou réinitialise les filtres."
   :"Aucune disponibilité dans la dernière capture."));
 }
 for(const [date,trips] of byDate){
  if(selectedDate&&date!==selectedDate) continue;
  const panel=textElement("details","day","");
  panel.open=Boolean(selectedDate)||date===byDate.keys().next().value;
  const summary=textElement("summary","","");
  const count=trips.length+" trajet"+(trips.length===1?"":"s");
  summary.append(textElement("span","",dateLabel(date)),textElement("span","day-count",count));
  const cards=textElement("div","day-trips","");
  for(const trip of trips) cards.append(journeyCard(trip));
  panel.append(summary,cards);
  content.append(panel);
 }
 list.replaceChildren(content);
}
filters.addEventListener("input",render);
filters.addEventListener("submit",event=>event.preventDefault());
filters.addEventListener("reset",()=>setTimeout(render,0));
render();
</script></body></html>"""


if __name__ == "__main__":
    main()
