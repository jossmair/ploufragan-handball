"""Generate the complete static website from the club data files."""
from pathlib import Path
from html import escape
from urllib.parse import quote
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import json
import os
import re
import subprocess

from scripts.match_windows import PARIS, first_calendar_week, paris_now, select_score_and_upcoming
from scripts.legends_album import album_html

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"


def resolve_build_id():
    """Return a deterministic deployed-version marker, with a safe local fallback."""
    candidate = os.environ.get("PHB_BUILD_ID", "").strip()
    if re.fullmatch(r"[0-9a-fA-F]{7,40}", candidate):
        return candidate[:7].lower()
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--short=7", "HEAD"],
            cwd=ROOT,
            check=True,
            capture_output=True,
            text=True,
            timeout=5,
        )
        candidate = result.stdout.strip()
        if re.fullmatch(r"[0-9a-fA-F]{7}", candidate):
            return candidate.lower()
    except (OSError, subprocess.SubprocessError):
        pass
    return "local"


BUILD_ID = resolve_build_id()
SITE_CONFIG = json.loads((DATA / "site.json").read_text(encoding="utf-8"))
CATEGORY_DATA = json.loads((DATA / "categories.json").read_text(encoding="utf-8"))
CATEGORIES = CATEGORY_DATA["categories"]
YOUTH_GALLERIES = json.loads((DATA / "youth_galleries.json").read_text(encoding="utf-8"))
SEASON = SITE_CONFIG["season"]
SEASON_DISPLAY = SEASON.replace("–", " / ")
SEASON_SLUG = SEASON.replace("–", "-")
CSS_VERSION = SITE_CONFIG["cssVersion"]
JS_VERSION = SITE_CONFIG["jsVersion"]
PLANNING_ASSET = f"assets/planning-{SEASON_SLUG}.svg"


def expand_site_tokens(value):
    if isinstance(value, str):
        return value.replace("{{season}}", SEASON)
    if isinstance(value, list):
        return [expand_site_tokens(item) for item in value]
    if isinstance(value, dict):
        return {key: expand_site_tokens(item) for key, item in value.items()}
    return value


RESULTS = json.loads((DATA / "results.json").read_text(encoding="utf-8"))
PRODUCTS = json.loads((DATA / "boutique.json").read_text(encoding="utf-8"))
SHOP_PRICES = json.loads((DATA / "shop-prices.json").read_text(encoding="utf-8"))
for product in PRODUCTS:
    product["price"] = SHOP_PRICES["prices"].get(product["url"], product["price"])
shop_price_date = datetime.fromisoformat(SHOP_PRICES["checkedAt"]).strftime("%d/%m/%Y")
IMAGE_DIMENSIONS = json.loads((DATA / "image_dimensions.json").read_text(encoding="utf-8"))
PARTNER_DATA = json.loads((DATA / "partenaires.json").read_text(encoding="utf-8"))
PARTNERS = PARTNER_DATA["partners"]
TEAM_LOGOS = json.loads((DATA / "team_logos.json").read_text(encoding="utf-8"))
TEAM_LOGO_IDS = json.loads((DATA / "team_logo_ids.json").read_text(encoding="utf-8")) if (DATA / "team_logo_ids.json").exists() else {}
LICENSES = json.loads((DATA / "inscriptions.json").read_text(encoding="utf-8"))
ARTICLES = expand_site_tokens(json.loads((DATA / "articles.json").read_text(encoding="utf-8")))
GALLERIES = expand_site_tokens(json.loads((DATA / "galeries.json").read_text(encoding="utf-8")))
SPONSOR_DATA = expand_site_tokens(json.loads((DATA / "partenariat.json").read_text(encoding="utf-8")))
SENIOR_DUTIES = json.loads((DATA / "permanences-seniors-masculins.json").read_text(encoding="utf-8"))
TEAM_DUTIES = {"seniors-masculins": SENIOR_DUTIES}
for duty_group in ("seniors-feminines", "u18-garcons"):
    TEAM_DUTIES[duty_group] = json.loads((DATA / f"permanences-{duty_group}.json").read_text(encoding="utf-8"))
    if TEAM_DUTIES[duty_group].get("season") != SEASON:
        raise ValueError(f"Saison incohérente pour les permanences {duty_group}")
HOME_MATCHES = json.loads((DATA / "home_matches.json").read_text(encoding="utf-8"))

for data_name, payload in (("results.json", RESULTS), ("inscriptions.json", LICENSES),
                           ("permanences-seniors-masculins.json", SENIOR_DUTIES)):
    if payload.get("season") != SEASON:
        raise ValueError(f"Saison incohérente dans {data_name}: {payload.get('season')!r} au lieu de {SEASON!r}")
if CATEGORIES.get("baby-hand", {}).get("age") != "3 à 5 ans" or "birthYears" in CATEGORIES.get("baby-hand", {}):
    raise ValueError("Baby Hand doit être défini par la tranche d’âge 3 à 5 ans, sans années de naissance")
for category_id in CATEGORY_DATA["landingOrder"] + CATEGORY_DATA["youthOrder"]:
    if category_id not in CATEGORIES:
        raise ValueError(f"Catégorie inconnue dans data/categories.json: {category_id}")
HELLOASSO_URL = LICENSES["helloasso_url"].strip()
TEAM_LOGOS_BY_NAME = {name.casefold(): path for name, path in TEAM_LOGOS.items()}
SHOP = "https://www.equipclub.com/category/ploufragan-handball"
INSTAGRAM = "https://www.instagram.com/ploufragan.hb/"
SITE_URL = SITE_CONFIG["siteUrl"]
GESTHAND_URL = "https://gesthand.net/"
TEAMPULSE_PLAY_URL = "https://play.google.com/store/apps/details?id=com.digitalplumecompany.boostyourteam&hl=fr"
TEAMPULSE_APP_STORE_URL = "https://apps.apple.com/fr/app/teampulse-gestion-d%C3%A9quipe/id1281004043"
ORG_ID = SITE_URL + "#organization"
WEBSITE_ID = SITE_URL + "#website"
OG_IMAGE = SITE_URL + "assets/og-phb.jpg"
SEO_META = {
    "index": ("PHB | Ploufragan Handball - Club pr\u00e8s de Saint-Brieuc", "Site officiel du PHB (Ploufragan Handball) : \u00e9quipes, entra\u00eenements, r\u00e9sultats, inscriptions et vie du club \u00e0 Ploufragan, pr\u00e8s de Saint-Brieuc."),
    "equipes": ("Équipes de handball à Ploufragan | PHB", "Découvrez les équipes du Ploufragan Handball, du Baby Hand aux seniors et aux loisirs, ainsi que leurs pages et horaires."),
    "baby-hand": ("Baby Hand 3 à 5 ans à Ploufragan | PHB", "Le Baby Hand du PHB accueille les filles et garçons de 3 à 5 ans à Ploufragan et Trégueux. Retrouvez les séances et les renseignements pour participer."),
    "ecole-de-hand": ("École de handball à Ploufragan | PHB", "L’école de hand du Ploufragan Handball : séances, encadrement et informations pour découvrir le handball près de Saint-Brieuc."),
    "jeunes": ("Équipes jeunes U11 à U18 | Ploufragan Handball", "Retrouvez les équipes jeunes U11, U13, U15 et U18 du Ploufragan Handball et accédez à leurs horaires, matchs et classements."),
    "u11-mixte": ("U11 mixte à Ploufragan | Ploufragan Handball", "Suivez l’équipe U11 mixte du PHB : entraînements, prochain match, dernier résultat et classement de sa poule."),
    "u13-filles": ("U13 filles | Ploufragan Handball", "Horaires, encadrement, prochain match, dernier résultat et classement de l’équipe U13 filles du Ploufragan Handball."),
    "u13-garcons": ("U13 garçons | Ploufragan Handball", "Retrouvez les entraînements, les matchs et le classement de l’équipe U13 garçons du Ploufragan Handball."),
    "u15-filles": ("U15 filles | Ploufragan Handball", "Consultez les horaires, le prochain match, le dernier résultat et le classement des U15 filles du PHB."),
    "u15-garcons": ("U15 garçons | Ploufragan Handball", "L’équipe U15 garçons du PHB : entraînements, encadrement, prochain match, résultats et classement."),
    "u18-garcons": ("U18 garçons | Ploufragan Handball", "Suivez les U18 garçons du Ploufragan Handball : horaires d’entraînement, matchs, résultats et classement."),
    "seniors-feminines": ("Seniors féminines | Ploufragan Handball", "Suivez les Seniors féminines du PHB à Ploufragan : entraînement, prochain match, dernier résultat et classement."),
    "seniors-masculins": ("Seniors masculins 1 et 2 | Ploufragan Handball", "Retrouvez les horaires des Seniors masculins du PHB et accédez aux pages des équipes 1 et 2."),
    "permanences-seniors-masculins": ("Permanences des matchs à domicile | Ploufragan Handball", "Prochains week-ends à domicile du PHB : responsables de salle et matchs de toutes les équipes publiés par FFHandball."),
    "seniors-masculins-1": ("Seniors masculins 1 | Ploufragan Handball", "L’équipe Seniors masculins 1 du PHB : entraînements, prochain match, dernier résultat et classement de poule."),
    "seniors-masculins-2": ("Seniors masculins 2 | Ploufragan Handball", "L’équipe Seniors masculins 2 du PHB : horaires, prochains matchs, derniers résultats et classement."),
    "loisirs": ("Handball loisir à Ploufragan | PHB", "Pratiquez le handball en loisir avec le Ploufragan Handball : horaire, lieu et contact pour rejoindre la séance."),
    "entrainements": ("Horaires des entraînements | Ploufragan Handball", "Consultez les horaires des entraînements du PHB par catégorie et les salles de Ploufragan et Trégueux."),
    "handball-college": ("Section handball au collège La Grande Métairie | PHB", "Nouveauté 2026 : section handball mixte au collège La Grande Métairie à Ploufragan. 1 h 30 de handball intégrée à l’emploi du temps scolaire, avec David Imbaud."),
    "club": ("Club de handball à Ploufragan | Ploufragan Handball", "Découvrez le Ploufragan Handball, son organisation, ses équipes et ses lieux de pratique près de Saint-Brieuc."),
    "inscriptions": (f"Inscription handball à Ploufragan {SEASON_SLUG} | PHB", f"Rejoignez le Ploufragan Handball en {SEASON} : catégories, années de naissance, tarifs et démarches de licence."),
    "resultats": ("Résultats et matchs | Ploufragan Handball", "Scores, prochains matchs, championnats et classements des équipes du Ploufragan Handball, issus de FFHandball."),
    "boutique": ("Boutique officielle du PHB | Ploufragan Handball", "Découvrez les vêtements et articles de la boutique officielle du Ploufragan Handball et commandez auprès du partenaire du club."),
    "partenaires": ("Partenaires du club | Ploufragan Handball", "Découvrez les entreprises et collectivités qui soutiennent le Ploufragan Handball à Ploufragan et dans les Côtes-d’Armor."),
    "devenir-partenaire": ("Devenir partenaire du PHB | Ploufragan Handball", "Soutenez le Ploufragan Handball : visibilité, partenariat adapté à votre entreprise et contact de la commission partenariats."),
    "blog": ("Blog du PHB | Ploufragan Handball", "Portraits, histoires et coulisses du Ploufragan Handball. Retrouvez les articles du club et ses équipes."),
    "galerie": ("Galerie photo du PHB | Ploufragan Handball", "Retrouvez les reportages photo des matchs et des événements du Ploufragan Handball."),
    "galeries/seniors-1-pays-de-dinan-2026": ("Seniors 1 à Pays de Dinan en photos | Ploufragan Handball", "Les photos du match des Seniors masculins 1 du PHB face au Pays de Dinan Handball Club le 26 septembre 2026."),
    "contact": ("Contact et salles | Ploufragan Handball", "Contactez le PHB et retrouvez les adresses des salles d’entraînement à Ploufragan et Trégueux."),
    "mentions-legales": ("Mentions légales | Ploufragan Handball", "Informations légales sur l’éditeur, l’hébergeur et les contenus du site officiel du Ploufragan Handball."),
    "confidentialite": ("Confidentialité et données personnelles | PHB", "Informations sur les données personnelles, les services externes et les moyens de contacter le Ploufragan Handball."),
}
SOCIAL_IMAGES = {
    "index": ("assets/og/home.jpg", 1200, 630, "Logo animé du Ploufragan Handball"),
    "club": ("assets/og/club.jpg", 1200, 630, "Identité visuelle du Ploufragan Handball"),
    "inscriptions": ("assets/og/inscriptions.jpg", 1200, 630, "Séance découverte au Ploufragan Handball"),
    "resultats": ("assets/og/results.jpg", 1200, 630, "Résultats du Ploufragan Handball"),
    "boutique": ("assets/og/boutique.jpg", 1200, 630, "Article de la boutique officielle du Ploufragan Handball"),
    "partenaires": ("assets/og/partenaires.jpg", 1200, 630, "Partenaires du Ploufragan Handball"),
    "blog": ("assets/og/blog.jpg", 1200, 630, "Premier bureau du Ploufragan Handball"),
    "galerie": ("assets/og/galerie-pays-de-dinan.jpg", 1200, 630, "Match des Seniors masculins 1 du Ploufragan Handball à Pays de Dinan"),
    "galeries/seniors-1-pays-de-dinan-2026": ("assets/og/galerie-pays-de-dinan.jpg", 1200, 630, "Match des Seniors masculins 1 du Ploufragan Handball à Pays de Dinan"),
    "baby-hand": ("assets/og/baby-hand.jpg", 1100, 1100, "Enfants du Baby Hand du Ploufragan Handball"),
    "ecole-de-hand": ("assets/og/ecole-de-hand.jpg", 1100, 1100, "École de hand du Ploufragan Handball"),
    "jeunes": ("assets/og/jeunes.jpg", 1100, 1100, "Équipes jeunes du Ploufragan Handball"),
    "u13-filles": ("assets/og/u13-filles.jpg", 1151, 1440, "Jeunes joueuses U13 du Ploufragan Handball"),
    "u18-garcons": ("assets/og/u18-garcons.jpg", 1151, 1440, "Jeunes joueurs U18 du Ploufragan Handball"),
    "seniors-feminines": ("assets/og/seniors-feminines.jpg", 1100, 1100, "Seniors féminines du Ploufragan Handball"),
    "seniors-masculins": ("assets/og/seniors-masculins.jpg", 1100, 1100, "Seniors masculins du Ploufragan Handball"),
    "seniors-masculins-1": ("assets/og/seniors-masculins.jpg", 1100, 1100, "Seniors masculins du Ploufragan Handball"),
    "seniors-masculins-2": ("assets/og/seniors-masculins.jpg", 1100, 1100, "Seniors masculins du Ploufragan Handball"),
    "loisirs": ("assets/og/loisirs.jpg", 1100, 1100, "Handball loisir au Ploufragan Handball"),
}
FACEBOOK_ICON = '<svg class="social-icon" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M13.5 8.25H16l.5-3h-3c-3.334 0-5 2-5 5v2H5.5v3h3V24H12v-8.75h3l.5-3H12V10.5c0-1.105.395-2.25 1.5-2.25Z"/></svg>'
INSTAGRAM_ICON = '<svg class="social-icon" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M12 2.163c3.204 0 3.584.012 4.85.07 3.252.148 4.771 1.691 4.919 4.919.058 1.265.069 1.645.069 4.849s-.012 3.584-.069 4.849c-.149 3.225-1.664 4.771-4.919 4.919-1.266.058-1.644.07-4.85.07-3.204 0-3.584-.012-4.849-.07-3.26-.149-4.771-1.699-4.919-4.92-.058-1.265-.07-1.644-.07-4.849 0-3.204.013-3.583.07-4.849C2.38 3.899 3.9 2.38 7.151 2.232 8.416 2.175 8.796 2.163 12 2.163ZM12 0C8.74 0 8.333.014 6.953.077 2.69.272.272 2.69.077 6.953.014 8.333 0 8.74 0 12s.014 3.668.077 5.048c.195 4.263 2.613 6.681 6.876 6.876C8.333 23.986 8.74 24 12 24s3.668-.014 5.048-.077c4.263-.195 6.681-2.613 6.876-6.876C23.986 15.668 24 15.26 24 12s-.014-3.668-.077-5.047C23.728 2.69 21.31.272 17.047.077 15.668.014 15.26 0 12 0Zm0 5.838A6.162 6.162 0 1 0 12 18.162 6.162 6.162 0 0 0 12 5.838ZM12 16a4 4 0 1 1 0-8 4 4 0 0 1 0 8Zm6.406-11.845a1.44 1.44 0 1 0 0 2.88 1.44 1.44 0 0 0 0-2.88Z"/></svg>'
PARTNER_ASSET_VERSION = "20260916-2"
TEAM_ASSET_VERSION = "20260914-2"
YOUTH_ORDER = CATEGORY_DATA["youthOrder"]
SCHEDULE = [
    (category["label"], "jeunes" if slug in YOUTH_ORDER else slug,
     [(slot["day"], slot["time"], slot["venue"]) for slot in category["training"]])
    for slug, category in CATEGORIES.items() if category.get("training")
]
TEAM_STAFF = {
    slug: (category["staff"]["role"], category["staff"]["names"])
    for slug, category in CATEGORIES.items() if category.get("staff")
}
GROUPS = [
    (slug, CATEGORIES[slug]["label"], CATEGORIES[slug]["landing"]["title"],
     CATEGORIES[slug]["landing"]["meta"], CATEGORIES[slug]["landing"]["mark"], None)
    for slug in CATEGORY_DATA["landingOrder"]
]
SPONSOR_TEAM = [("Jérôme", "QUEMENER"), ("Thomas", "MIEUDONNET"),
                ("Arnaud", "DE LA HAUSSERAY"), ("Guillaume", "MICHEL"),
                ("Maxime", "PHILIPPE")]
# Birth-year ranges are the published current-season Ligue de Bretagne age brackets.
# Photos are archival club photos, not claimed to be the current-season roster.
YOUTH_TEAMS = [
    (slug, CATEGORIES[slug]["label"], CATEGORIES[slug]["label"],
     CATEGORIES[slug]["birthYears"], CATEGORIES[slug]["resultLabel"],
     CATEGORIES[slug].get("youthPhoto"))
    for slug in YOUTH_ORDER
]
YOUTH_BY_SCHEDULE = {item[2]: item for item in YOUTH_TEAMS}
CARD_PHOTOS = {
    slug: category["landing"]["cardPhoto"]
    for slug, category in CATEGORIES.items()
    if category.get("landing", {}).get("cardPhoto")
}
NAV = [("index","Accueil"),("club","Club"),("equipes","Équipes"),("entrainements","Pratiquer"),("resultats","Championnats"),("stage-ete","Stage été 2027"),("kalon-2027","Kalon 2027"),("boutique","Boutique"),("contact","Contact")]

def button(text, href, secondary=False, external=False):
    extra = ' target="_blank" rel="noopener noreferrer"' if external else ""
    download = f' download="PHB-planning-{SEASON_SLUG}.svg"' if text.startswith("Télécharger le planning") else ""
    return f'<a class="button {"button-secondary" if secondary else ""}" href="{escape(href, quote=True)}"{extra}{download}>{text}<span aria-hidden="true"><svg class="phb-ui-icon phb-ui-arrow" width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false"><path d="M6 3h15v15h-3V8.12L5.12 21 3 18.88 15.88 6H6z"/></svg></span></a>'

def social_icon(platform, branded=True):
    icon = FACEBOOK_ICON if platform == "facebook" else INSTAGRAM_ICON
    if not branded:
        return icon
    return f'<span class="social-icon-wrap {platform}" aria-hidden="true">{icon}</span>'

def mail(subject): return "mailto:ploufraganhandball@gmail.com?subject=" + quote(subject)

def heading(title, section, intro="", back=None, css_class="", extra=""):
    crumb = f'<a href="{back[0]}">{back[1]}</a><span aria-hidden="true">/</span>' if back else ""
    copy = f'''<p class="eyebrow">PLOUFRAGAN HANDBALL <span>{SEASON_DISPLAY}</span></p><h1>{title}</h1>{f'<p class="page-intro">{intro}</p>' if intro else ''}'''
    if 'animated-heading' in css_class:
        copy = f'<div class="heading-copy">{copy}</div>'
    return f'''<header class="page-heading container{f' {css_class}' if css_class else ''}" data-reveal><nav class="breadcrumb" aria-label="Fil d’Ariane"><a href="/">Accueil</a><span aria-hidden="true">/</span>{crumb}<span aria-current="page">{section}</span></nav>{copy}{extra}</header>'''


def heading_video(source, poster, marker, css_class):
    return (
        f'<div class="heading-intro-media {css_class}" data-heading-video-stage aria-hidden="true">'
        f'<video data-heading-video {marker} muted playsinline preload="metadata" '
        f'poster="{poster}" width="1280" height="720" tabindex="-1">'
        f'<source src="{source}" type="video/mp4">'
        '</video>'
        '</div>'
    )

def schedule(group=None, category=None):
    rows=[]
    for name, slug, slots in SCHEDULE:
        if group and group != slug: continue
        if category and category != name: continue
        cells=''.join(f'<td><div class="slot"><strong>{day} <span>{time}</span></strong><span class="venue">{venue}</span></div></td>' for day,time,venue in slots)
        if len(slots)==1: cells += '<td class="empty-slot">—</td>'
        destination = YOUTH_BY_SCHEDULE[name][0] if name in YOUTH_BY_SCHEDULE else slug
        rows.append(f'<tr data-schedule-name="{escape(name, quote=True)}"><th scope="row"><a href="{destination}.html">{name}</a></th>{cells}</tr>')
    return f'<div class="table-scroll"><table class="schedule"><caption class="sr-only">Entraînements {SEASON}. F : filles, G : garçons.</caption><thead><tr><th>Catégorie</th><th>Séance 1</th><th>Séance 2</th></tr></thead><tbody>'+''.join(rows)+'</tbody></table></div>'

def team_card(group):
    slug,name,title,meta,mark,photo=group
    card_photo = CARD_PHOTOS.get(slug)
    photo_dimensions = (1100, 825) if slug == "loisirs" else (1100, 1100)
    visual=f'<div class="card-photo"><img src="assets/{card_photo}" alt="{name} du PHB" width="{photo_dimensions[0]}" height="{photo_dimensions[1]}" loading="lazy" decoding="async"></div>' if card_photo else f'<div class="category-mark" aria-hidden="true">{mark}</div>'
    footer = "Informations et horaires"
    return f'<a class="team-card {"has-photo" if card_photo else ""}" href="{slug}.html" data-team="{slug}" data-reveal data-tilt>{visual}<div class="team-card-copy"><p class="eyebrow">{SEASON_DISPLAY}</p><h2>{title}</h2><p class="team-meta">{meta}</p><span class="card-bottom">{footer} <span aria-hidden="true"><svg class="phb-ui-icon phb-ui-arrow" width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false"><path d="M6 3h15v15h-3V8.12L5.12 21 3 18.88 15.88 6H6z"/></svg></span></span></div></a>'

def fr_date(value):
    d=datetime.fromisoformat(value); months=["janvier","février","mars","avril","mai","juin","juillet","août","septembre","octobre","novembre","décembre"]
    return f'{d.day} {months[d.month-1]} · {d:%Hh%M}'.replace("h00", "h")

def match_team(name, side, team_id=None):
    logo = TEAM_LOGO_IDS.get(str(team_id)) if team_id else None
    logo = logo or TEAM_LOGOS_BY_NAME.get(name.casefold())
    if name.casefold() in {"ploufragan handball", "ploufragan handball 1", "ploufragan handball 2"}:
        logo = "assets/logo-phb-embleme.webp"
    if logo:
        phb_class = " team-logo-phb" if name.casefold() in {"ploufragan handball", "ploufragan handball 1", "ploufragan handball 2"} else ""
        badge = f'<span class="team-logo-disc{phb_class}" aria-hidden="true"><img src="{escape(logo, quote=True)}?v={TEAM_ASSET_VERSION}" alt="" width="240" height="240" loading="lazy"></span>'
    else:
        badge = ''
    return f'<span class="match-team match-{side}"><span class="match-team-name">{escape(name)}</span>{badge}</span>'


def score_text(value):
    return 'forfait' if value == 'FO' else str(value)


def score_span(value, is_phb=False, animate=False):
    style = ' class="is-phb-score"' if is_phb else ''
    counter = f' data-score-number data-value="{value}"' if animate and isinstance(value, int) else ''
    return f'<span{style}{counter} aria-hidden="true">{escape(str(value))}</span>'


def match_outcome(match):
    club = match['homeScore'] if match['clubSide'] == 'home' else match['awayScore']
    other = match['awayScore'] if match['clubSide'] == 'home' else match['homeScore']
    if club == 'FO':
        return 'loss', 'Forfait'
    if other == 'FO':
        return 'win', 'Victoire'
    if isinstance(club, int) and isinstance(other, int):
        outcome = 'win' if club > other else 'loss' if club < other else 'draw'
        return outcome, {'win': 'Victoire', 'loss': 'Défaite', 'draw': 'Nul'}[outcome]
    return 'draw', 'Résultat officiel'


def results_team_key(category, name):
    number = name.rsplit(' ', 1)[-1]
    return category + ' ' + number if category == 'U13 garcons' and number in {'1', '2'} else category


def match_card(m, pending_score=False):
    if m["played"]:
        outcome, badge = match_outcome(m)
        home = score_span(m['homeScore'], m['clubSide'] == 'home', animate=True)
        away = score_span(m['awayScore'], m['clubSide'] == 'away', animate=True)
        accessible = f"Score {score_text(m['homeScore'])} à {score_text(m['awayScore'])}"
        score=f'''<div class="match-result"><strong class="match-score" data-score><span class="sr-only">{accessible}</span>{home}<i aria-hidden="true">—</i>{away}</strong><span class="outcome {outcome}">{badge}</span></div>'''
    else:
        label = "En attente" if pending_score else "À venir"
        score=f'<div class="match-result"><strong class="match-time">{label}</strong></div>'
    location = match_location(m) if not m["played"] else ""
    card_label = clean_label(m['category'])
    filter_label = results_team_key(m['category'], m['home'] if m['clubSide'] == 'home' else m['away'])
    club_name = m['home'] if m['clubSide'] == 'home' else m['away']
    if m['category'] == 'U13 garcons' and club_name.rsplit(' ', 1)[-1] in {'1', '2'}:
        card_label += ' · Équipe ' + club_name.rsplit(' ', 1)[-1]
    date_html = (f'<time datetime="{m["date"]}">{fr_date(m["date"])}</time>' if m.get('date')
                 else f'<span>Journée du {escape(m["calendarStart"][8:10] + "/" + m["calendarStart"][5:7])} au {escape(m["calendarEnd"][8:10] + "/" + m["calendarEnd"][5:7])} · date et horaire à confirmer</span>')
    return f'''<article class="match-card" data-results-item data-team="{escape(filter_label, quote=True)}" data-reveal><a class="match-card-primary" href="{escape(m['url'],quote=True)}" target="_blank" rel="noopener noreferrer"><div class="match-top"><span>{escape(card_label)}</span>{date_html}</div><div class="match-main">{match_team(m['home'], 'home', m.get('homeTeamId'))}{score}{match_team(m['away'], 'away', m.get('awayTeamId'))}</div><span class="match-source">FFHandball <svg class="phb-ui-icon phb-ui-arrow" width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false"><path d="M6 3h15v15h-3V8.12L5.12 21 3 18.88 15.88 6H6z"/></svg></span></a>{location}</article>'''


def match_location(match):
    if match["clubSide"] == "home":
        return '<div class="match-location"><span class="match-location-badge is-home">À domicile</span></div>'
    venue = match.get("venue") or {}
    raw_name = venue.get("name") or "Salle de l’équipe adverse"
    venue_names = {
        "sos oceane": "Salle Océane",
        "sos erquy": "Salle omnisports d’Erquy",
        "chaptal": "Gymnase Chaptal",
        "salle omnisport": "Salle omnisports",
        "salle omnisports": "Salle omnisports",
    }
    name = venue_names.get(raw_name.casefold(), raw_name)
    city = venue.get("city") or ""
    street = venue.get("street") or ""
    postal_code = venue.get("postalCode") or ""
    address = ", ".join(filter(None, (name, street, " ".join(filter(None, (postal_code, city))), "France")))
    query = address or f"{match['home']} handball"
    maps_url = "https://www.google.com/maps/dir/?api=1&destination=" + quote(query) + "&travelmode=driving&dir_action=navigate"
    venue_label = " · ".join(filter(None, (name, city)))
    street_label = " · ".join(filter(None, (street, " ".join(filter(None, (postal_code, city))))))
    address_line = f'<small>{escape(street_label)}</small>' if street_label else ''
    return f'''<div class="match-location"><span class="match-location-badge is-away">À l’extérieur</span><span class="match-venue"><strong>{escape(venue_label)}</strong>{address_line}</span><a class="match-map" href="{escape(maps_url, quote=True)}" target="_blank" rel="noopener noreferrer" aria-label="Démarrer l’itinéraire vers {escape(venue_label, quote=True)}">Itinéraire <span aria-hidden="true"><svg class="phb-ui-icon phb-ui-arrow" width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false"><path d="M6 3h15v15h-3V8.12L5.12 21 3 18.88 15.88 6H6z"/></svg></span></a></div>'''

def clean_label(label):
    return (label.replace("feminines", "féminines")
                 .replace("garcons", "garçons"))

def competition_detail(team):
    label = clean_label(team["label"])
    if sum(t['label'] == team['label'] for t in RESULTS.get('teams', [])) > 1:
        name = team.get('teamName', team['pool'])
        number = name.rsplit(' ', 1)[-1]
        label += ' · ' + ('Équipe ' + number if number.isdecimal() else name)
    rows = team.get("standings", [])
    club = next((row for row in rows if row["club"]), None)
    rank = f'{club["position"]}<span> / {len(rows)}</span>' if club else "—"
    rank_note = (f'{club["points"]} {"point" if club["points"] == 1 else "points"} · {club["played"]} {"match joué" if club["played"] == 1 else "matchs joués"}' if club["played"] else 'Classement provisoire · aucun match joué') if club else "Classement disponible sur FFHandball"
    standings = ''.join(
        f'<tr class="{"is-phb" if row["club"] else ""}"><td>{row["position"]}</td><th scope="row">{escape(clean_label(row["team"]))}</th><td>{row["played"]}</td><td>{row["points"]}</td></tr>'
        for row in rows
    )
    table = f'<div class="pool-table-scroll"><table class="pool-table"><thead><tr><th scope="col">#</th><th scope="col">Équipe</th><th scope="col">J</th><th scope="col">Pts</th></tr></thead><tbody>{standings}</tbody></table></div>' if rows else '<p class="season-empty">Classement non publié à ce jour.</p>'
    team_matches = [m for m in RESULTS["matches"] if m["category"] == team["label"]]
    if team.get('internalId'):
        team_matches = [m for m in team_matches
                        if str(team['internalId']) in (m.get('homeTeamId'), m.get('awayTeamId'))]
    weekend_matches, future, weekend_active = select_score_and_upcoming(team_matches, paris_now())
    related = [m for m in team_matches if m["played"]]
    latest = max(related, key=lambda match: match["date"], default=None)
    if weekend_active:
        result = ''.join(match_card(match, pending_score=not match["played"]) for match in weekend_matches) or '<p class="season-empty">Aucun match annoncé pour cette équipe ce week-end.</p>'
    elif latest:
        home = score_span(latest['homeScore'], latest['clubSide'] == 'home')
        away = score_span(latest['awayScore'], latest['clubSide'] == 'away')
        score = f'{home}<i aria-hidden="true">–</i>{away}'
        accessible = f"Score {score_text(latest['homeScore'])} à {score_text(latest['awayScore'])}"
        result = f'<a class="season-result" href="{escape(latest["url"], quote=True)}" target="_blank" rel="noopener noreferrer"><time datetime="{latest["date"]}">{fr_date(latest["date"])}</time><span class="season-result-teams"><span>{escape(clean_label(latest["home"]))}</span><strong class="season-result-score" aria-label="{accessible}">{score}</strong><span>{escape(clean_label(latest["away"]))}</span></span><span class="season-source">Feuille de match FFHandball <svg class="phb-ui-icon phb-ui-arrow" width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false"><path d="M6 3h15v15h-3V8.12L5.12 21 3 18.88 15.88 6H6z"/></svg></span></a>'
    else:
        result = '<p class="season-empty">Aucun résultat publié pour cette équipe.</p>'
    standings_card = f'''<article class="team-season-card" data-reveal><div class="team-season-head"><div><p class="eyebrow">{escape(team["pool"])}</p><h2>CLASSEMENT · {escape(label)}</h2></div><a href="{escape(team["url"], quote=True)}" target="_blank" rel="noopener noreferrer">Fiche équipe <svg class="phb-ui-icon phb-ui-arrow" width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false"><path d="M6 3h15v15h-3V8.12L5.12 21 3 18.88 15.88 6H6z"/></svg></a></div><div class="team-rank"><div><small>POSITION DANS LA POULE</small><strong>{rank}</strong><span>{rank_note}</span></div></div>{table}<a class="season-ranking-link" href="{escape(team["ranking"], quote=True)}" target="_blank" rel="noopener noreferrer">Classement complet sur FFHandball <svg class="phb-ui-icon phb-ui-arrow" width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false"><path d="M6 3h15v15h-3V8.12L5.12 21 3 18.88 15.88 6H6z"/></svg></a></article>'''
    result_title = "SCORES DU WEEK-END" if weekend_active else "DERNIER RÉSULTAT"
    result_card = f'''<article class="team-last-card" data-reveal><p class="eyebrow">{escape(label)}</p><h2>{result_title}</h2>{result}</article>'''
    next_match = min(future, key=lambda match: match["date"], default=None)
    pending_calendar = team.get('undatedMatches', [])
    if pending_calendar and (not next_match or pending_calendar[0]['calendarStart'] <= next_match['date'][:10]):
        next_match = pending_calendar[0]
    next_content = match_card(next_match) if next_match else '<p class="season-empty">Aucun prochain match annoncé pour cette équipe.</p>'
    next_card = f'<article class="team-next-card" data-reveal><p class="eyebrow">{escape(label)}</p><h2>PROCHAIN MATCH</h2>{next_content}</article>'
    return standings_card, result_card, next_card

def partner_image(name, alt=""):
    logo = PARTNER_DATA["logos"].get(name)
    return f'<img src="{escape(logo, quote=True)}?v={PARTNER_ASSET_VERSION}" alt="{escape(alt, quote=True)}" width="96" height="96" decoding="async" loading="lazy">' if logo else ""


def sponsor_marquee():
    items=''.join(f'<li><a href="{escape(PARTNER_DATA["websites"][name], quote=True)}" target="_blank" rel="sponsored noopener">{partner_image(name)}{escape(name)}</a></li>' for name,address,handle in PARTNERS)
    duplicate=''.join(f'<span>{partner_image(name)}{escape(name)}</span>' for name,address,handle in PARTNERS)
    return f'''<aside class="sponsor-marquee" id="sponsors" aria-label="Partenaires du Ploufragan Handball"><div class="sponsor-marquee-title"><span>PARTENAIRES</span></div><button class="sponsor-pause" type="button" aria-label="Mettre en pause le bandeau des partenaires" aria-pressed="false" hidden><span aria-hidden="true"><svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor"><path d="M6 4h4v16H6zM14 4h4v16h-4z"/></svg></span></button><div class="sponsor-marquee-window"><div class="sponsor-track"><ul class="sponsor-list">{items}</ul><div class="sponsor-clone" aria-hidden="true">{duplicate}</div></div></div></aside>'''

def product_category(product):
    name = product["name"].upper()
    if any(word in name for word in ("SAC ", "SAC A", "CHAUSSETTES", "CLAQUETTES", "GOURDE")):
        return "accessoires"
    if "ENFANT" in name:
        return "enfant"
    if "FEMME" in name:
        return "femme"
    return "homme"


def product_categories(product):
    primary = product_category(product)
    categories = [primary]
    name = product["name"].upper()
    child_to_adult = primary == "homme" and not any(
        label in name for label in ("SWEAT A CAPUCHE ADULTE", "T SHIRT COTON HOMME")
    )
    if child_to_adult:
        categories.append("enfant")
    return categories


def product_card(product):
    variants=product.get("variants") or [{"image":product["image"],"label":"Article"}]
    colors=product.get("colors") or [v.get("label",f"Vue {n+1}") for n,v in enumerate(variants)]
    slides=''.join(f'''<img class="product-slide{' is-active' if n==0 else ''}" src="{escape(v['image'],quote=True)}" alt="{escape(product['name'].replace('PLOUFRAGAN HB - ','').title())} — {escape(colors[n] if n<len(colors) else v.get('label','Vue'))}" width="{IMAGE_DIMENSIONS[v['image']][0]}" height="{IMAGE_DIMENSIONS[v['image']][1]}" loading="lazy" decoding="async" data-product-slide data-label="{escape(colors[n] if n<len(colors) else v.get('label','Vue'), quote=True)}">''' for n,v in enumerate(variants))
    controls='''<div class="product-controls"><button type="button" data-carousel-prev aria-label="Couleur précédente"><span class="carousel-arrow carousel-arrow-prev" aria-hidden="true"></span></button><button type="button" data-carousel-next aria-label="Couleur suivante"><span class="carousel-arrow carousel-arrow-next" aria-hidden="true"></span></button></div>''' if len(variants)>1 else ''
    categories = " ".join(product_categories(product))
    return f'''<article class="product-card" data-shop-item data-shop-category="{categories}" data-reveal><div class="product-carousel" data-product-carousel><div class="product-slides">{slides}</div><button class="product-zoom-trigger" type="button" data-shop-zoom aria-expanded="false" aria-haspopup="dialog" aria-label="Agrandir {escape(product['name'].replace('PLOUFRAGAN HB - ',''),quote=True)}"></button>{controls}</div><div class="product-copy"><h2>{escape(product['name'].replace('PLOUFRAGAN HB - ',''))}</h2><strong>{escape(product['price'])}</strong><a href="{escape(product['url'],quote=True)}" target="_blank" rel="noopener noreferrer">Commander sur Equip Club <span aria-hidden="true"><svg class="phb-ui-icon phb-ui-arrow" width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false"><path d="M6 3h15v15h-3V8.12L5.12 21 3 18.88 15.88 6H6z"/></svg></span></a></div></article>'''

def breadcrumb_schema(slug, title):
    if slug in ("index", "404"):
        return None
    parents = [("Accueil", SITE_URL)]
    if slug.startswith("articles/"):
        parents.append(("Blog", SITE_URL + "blog.html"))
    elif slug in {"baby-hand", "ecole-de-hand", "jeunes", "loisirs", "seniors-feminines", "seniors-masculins"}:
        parents.append(("Équipes", SITE_URL + "equipes.html"))
    elif slug.startswith("u") and "-" in slug:
        parents.extend([("Équipes", SITE_URL + "equipes.html"), ("Équipes jeunes", SITE_URL + "jeunes.html")])
    elif slug.startswith("seniors-masculins-"):
        parents.extend([("Équipes", SITE_URL + "equipes.html"), ("Seniors masculins", SITE_URL + "seniors-masculins.html")])
    elif slug.startswith("permanences-"):
        duty_parent = slug.removeprefix("permanences-")
        duty_name = {"seniors-masculins": "Seniors masculins", "seniors-feminines": "Seniors féminines", "u18-garcons": "U18 garçons"}[duty_parent]
        parents.extend([("Équipes", SITE_URL + "equipes.html"), (duty_name, SITE_URL + duty_parent + ".html")])
    url = SITE_URL + slug + ".html"
    parents.append((title, url))
    return {"@type": "BreadcrumbList", "@id": url + "#breadcrumb",
            "itemListElement": [{"@type": "ListItem", "position": i, "name": name, "item": link}
                                for i, (name, link) in enumerate(parents, 1)]}


def structured_data_for(slug, title):
    canonical = SITE_URL if slug == "index" else SITE_URL + slug + ".html"
    data = []
    if slug == "index":
        data.append({
            "@type": "SportsOrganization", "@id": ORG_ID,
            "name": "Ploufragan Handball", "alternateName": ["PHB", "Ploufragan HB"],
            "url": SITE_URL, "logo": SITE_URL + "assets/logo-phb-search.png",
            "sport": "Handball", "email": "ploufraganhandball@gmail.com",
            "telephone": "+33636618800",
            "address": {"@type": "PostalAddress", "streetAddress": "Pôle associatif, 22 rue de la Mairie",
                        "postalCode": "22440", "addressLocality": "Ploufragan", "addressCountry": "FR"},
            "location": {"@type": "Place", "name": "Complexe sportif du Haut-Champ",
                         "address": {"@type": "PostalAddress", "streetAddress": "Allée des Glénan",
                                     "postalCode": "22440", "addressLocality": "Ploufragan",
                                     "addressCountry": "FR"}},
            "sameAs": ["https://www.facebook.com/ploufragan.hb/", INSTAGRAM],
        })
        data.append({"@type": "WebSite", "@id": WEBSITE_ID, "name": "Ploufragan Handball",
                     "alternateName": ["PHB", "Ploufragan HB"],
                     "url": SITE_URL, "inLanguage": "fr-FR", "publisher": {"@id": ORG_ID}})
    if slug != "404":
        data.append({"@type": "WebPage", "@id": canonical + "#webpage",
                     "name": SEO_META.get(slug, (title,))[0], "url": canonical,
                     "inLanguage": "fr-FR", "isPartOf": {"@id": WEBSITE_ID},
                     "publisher": {"@id": ORG_ID}})
    crumb = breadcrumb_schema(slug, title)
    if crumb:
        data.append(crumb)
    competitive = {item[0] for item in YOUTH_TEAMS} | {"seniors-feminines", "seniors-masculins-1", "seniors-masculins-2"}
    if slug in competitive:
        data.append({"@type": "SportsTeam", "@id": canonical + "#team",
                     "name": title, "sport": "Handball", "url": canonical,
                     "parentOrganization": {"@id": ORG_ID}})
    return json.dumps({"@context": "https://schema.org", "@graph": data},
                      ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


NAV_SECTIONS = {
    "club": [
        ("Le club", [("club.html", "Présentation"), ("club.html#organigramme", "Organigramme")]),
        ("Vie du club", [("blog.html", "Le blog"), ("galerie.html", "Galeries photo")]),
        ("Partenaires", [("partenaires.html", "Nos partenaires"), ("devenir-partenaire.html", "Devenir partenaire")]),
    ],
    "equipes": [
        ("Seniors et loisirs", [(key + ".html", CATEGORY_DATA["categories"][key]["label"])
            for key in ("seniors-masculins", "seniors-feminines", "loisirs")]),
        ("Équipes jeunes", [(key + ".html", CATEGORY_DATA["categories"][key]["label"])
            for key in ("u18-garcons", "u15-filles", "u15-garcons", "u13-filles", "u13-garcons", "u11-mixte")]),
        ("École de hand", [(key + ".html", CATEGORY_DATA["categories"][key]["label"])
            for key in ("baby-hand", "ecole-de-hand")]),
    ],
    "resultats": [("Suivre le PHB", [
        ("resultats.html#resultats", "Résultats"),
        ("resultats.html#prochains-matchs", "Prochains matchs"),
        ("resultats.html#classements", "Classements"),
    ])],
    "entrainements": [
        ("Pratiquer le handball", [("entrainements.html", "Les entraînements"), ("entrainements.html#salles", "Les salles")]),
        ("Le handball autrement", [("handball-college.html", "Section handball"), ("stage-ete.html", "Stage d’été · U13 et U15")]),
    ],
}


def navigation_html(slug, active):
    active = {"blog": "club", "galerie": "club", "partenaires": "club"}.get(active, active)
    items = []
    for key, label in NAV:
        href = "/" if key == "index" else key + ".html"
        sections = NAV_SECTIONS.get(key)
        paths = {url.split("#")[0].removesuffix(".html") for _, links in sections or [] for url, _ in links}
        selected = active == key or slug in paths or key == "equipes" and slug in {"seniors-masculins-1", "seniors-masculins-2"}
        if slug == "articles/histoire-ploufragan-handball":
            selected = key == "club"
        current = ' aria-current="page"' if slug == key else ''
        state = ' class="is-active"' if selected else ''
        link = f'<a href="{href}"{current}{state}>{label}</a>'
        if not sections:
            items.append(link)
            continue
        groups = []
        for heading_text, links in sections:
            heading_html = f'<p class="nav-section-title">{heading_text}</p>' if heading_text else ''
            entries = ''.join(f'<li><a href="{url}"' + (' aria-current="page"' if url == slug + '.html' else '') + f'>{escape(text)}</a></li>' for url, text in links)
            groups.append(f'<div class="nav-section">{heading_html}<ul>{entries}</ul></div>')
        footer = '<a class="nav-all" href="equipes.html">Voir toutes les équipes <span aria-hidden="true">→</span></a>' if key == "equipes" else ''
        items.append(f'<div class="nav-group{" is-active" if selected else ""}" data-nav-group><div class="nav-group-heading">{link}<button type="button" class="nav-sub-toggle" aria-label="Sous-menu {label}" aria-expanded="false" aria-controls="nav-sub-{key}" aria-haspopup="true"><span class="nav-sub-label" aria-hidden="true">{label}</span><span class="nav-sub-chevron" aria-hidden="true"></span></button></div><div class="nav-submenu{" nav-teams" if key == "equipes" else ""}" id="nav-sub-{key}"><div class="nav-submenu-inner">{"".join(groups)}{footer}</div></div></div>')
    return ''.join(items)


def page(slug, title, body, active=None, description=None, show_partner_marquee=True,
         page_title=None, social_image=None, open_graph_type="website", body_page=None,
         extra_head=""):
    active=active or slug
    heading_images = {
        'index': 'assets/photos/home-handball-action-bg.webp',
        'club': 'assets/photos/page-headings/club.webp',
        'resultats': 'assets/photos/page-headings/resultats.webp',
    }
    if slug in heading_images:
        extra_head += (f'<link rel="preload" as="image" href="{heading_images[slug]}" media="(min-width:851px)" fetchpriority="high"><link rel="preload" as="image" href="assets/photos/home-handball-action-mobile.webp" media="(max-width:850px)" fetchpriority="high">' if slug == 'index' else f'<link rel="preload" as="image" href="{heading_images[slug]}" fetchpriority="high">')
    if 'data-org-coach' in body and 'assets/club.css' not in extra_head:
        extra_head += '<link rel="stylesheet" href="assets/club.css?v=20261005-20"><script src="assets/club.js?v=20261005-2" defer></script>'
    if "data-u13-card" in body or "data-player-position-showcase" in body:
        extra_head += '<link rel="stylesheet" href="assets/player-card-zoom.css?v=20261005-2"><script src="assets/player-card-zoom.js?v=20261005-2" defer></script>'
    if 'data-photo-carousel' in body:
        extra_head += '<link rel="stylesheet" href="assets/gallery-fullscreen.css?v=20261012-1"><script src="assets/gallery-fullscreen.js?v=20261012-1" defer></script>'
    if "team-detail-grid" in body or "senior-landing" in body:
        extra_head += '<link rel="stylesheet" href="assets/team-layout.css?v=20261012-2"><link rel="stylesheet" href="assets/team-shortcuts.css?v=20261012-8"><script src="assets/team-shortcuts.js?v=20261012-1" defer></script>'
    if slug == "u18-garcons":
        extra_head += '<link rel="stylesheet" href="assets/coach-surprise.css?v=20261009-2"><script src="assets/coach-surprise.js?v=20261010-1" defer></script>'
    if slug == "boutique":
        extra_head += '<link rel="stylesheet" href="assets/shop-zoom.css?v=20261006-1"><script src="assets/shop-zoom.js?v=20261010-2" defer></script>'
    if slug == "devenir-partenaire":
        extra_head += '<link rel="stylesheet" href="assets/sponsor-page.css?v=20261007-3">'
    nav = navigation_html(slug, active)
    metadata = SEO_META.get(slug)
    description = metadata[1] if metadata else (description or f"{title} | Ploufragan Handball")
    path = "" if slug == "index" else f"{slug}.html"
    canonical = SITE_URL + path
    page_title = page_title or (metadata[0] if metadata else f"{title} | Ploufragan Handball")
    robots = "noindex,follow" if (slug == "404" or slug.startswith("permanences-")) else "index,follow,max-image-preview:large,max-snippet:-1,max-video-preview:-1"
    structured_data = structured_data_for(slug, title)
    social_image = social_image or SOCIAL_IMAGES.get(slug)
    og_url = SITE_URL + social_image[0] if social_image else OG_IMAGE
    og_width, og_height = (social_image[1], social_image[2]) if social_image else (1200, 630)
    og_type = "image/jpeg"
    og_alt = social_image[3] if social_image else "Ploufragan Handball — club de handball près de Saint-Brieuc"
    seo=f'''<link rel="canonical" href="{canonical}"><meta name="robots" content="{robots}"><meta property="og:locale" content="fr_FR"><meta property="og:type" content="{open_graph_type}"><meta property="og:site_name" content="Ploufragan Handball"><meta property="og:title" content="{escape(page_title,quote=True)}"><meta property="og:description" content="{escape(description,quote=True)}"><meta property="og:url" content="{canonical}"><meta property="og:image" content="{og_url}"><meta property="og:image:secure_url" content="{og_url}"><meta property="og:image:type" content="{og_type}"><meta property="og:image:width" content="{og_width}"><meta property="og:image:height" content="{og_height}"><meta property="og:image:alt" content="{escape(og_alt,quote=True)}"><meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="{escape(page_title,quote=True)}"><meta name="twitter:description" content="{escape(description,quote=True)}"><meta name="twitter:image" content="{og_url}"><link rel="sitemap" type="application/xml" href="{SITE_URL}sitemap.xml"><script type="application/ld+json">{structured_data}</script>{extra_head}'''
    marquee = sponsor_marquee() if show_partner_marquee else ""
    base_tag = '<base href="/">' if slug == "404" else ""
    favicon = '<link rel="icon" href="assets/favicon.ico?v=20261007-1" sizes="any"><link rel="icon" href="assets/favicon-48.png?v=20261007-1" type="image/png" sizes="48x48"><link rel="icon" href="assets/favicon-192.png?v=20261007-1" type="image/png" sizes="192x192"><link rel="apple-touch-icon" href="assets/apple-touch-icon.png?v=20261007-1" sizes="180x180"><link rel="manifest" href="manifest.webmanifest">'
    fonts = '<link rel="preload" href="assets/fonts/barlow-condensed-italic-800.woff2" as="font" type="font/woff2" crossorigin><link rel="preload" href="assets/fonts/inter-normal-400-700.woff2" as="font" type="font/woff2" crossorigin><link rel="stylesheet" href="assets/fonts/fonts.css">'
    no_script_navigation = '''<noscript><style>.nav-group:hover>.nav-submenu,.nav-group:focus-within>.nav-submenu{visibility:visible;opacity:1;transform:none}@media(max-width:850px){.menu-toggle{display:none!important}.header-inner{flex-wrap:wrap}#navigation{position:static!important;display:flex!important;opacity:1!important;visibility:visible!important;pointer-events:auto!important;transform:none!important;clip-path:none!important;width:100%!important;flex:1 0 100%;max-height:none!important;padding:8px 0 18px!important;flex-direction:column;align-items:stretch;gap:0}.nav-sub-toggle{display:none!important}.nav-group-heading>a{display:block!important}.nav-submenu{grid-template-rows:1fr!important;visibility:visible!important}.nav-submenu-inner{visibility:visible!important}}</style></noscript>'''
    return f'''<!doctype html><html lang="fr"><head>{base_tag}<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="theme-color" content="#101012"><meta name="description" content="{escape(description,quote=True)}"><meta name="phb-build" content="{BUILD_ID}">{seo}<title>{escape(page_title)}</title>{favicon}{fonts}<link rel="stylesheet" href="assets/site.min.css?v={CSS_VERSION}"><link rel="stylesheet" href="assets/ui-icons.css?v=20261010-1"><link rel="stylesheet" href="assets/navigation.css?v=20261010-1"><script src="assets/navigation.js?v=20261010-1" defer></script>{no_script_navigation}<script src="assets/site.min.js?v={JS_VERSION}" defer></script></head><body data-page="{body_page or slug}"><div class="site-texture" aria-hidden="true"></div><img class="watermark" src="assets/logo-phb.webp" alt="" width="512" height="512" aria-hidden="true"><div class="scroll-progress" aria-hidden="true"></div><a class="skip-link" href="#contenu">Aller au contenu</a><header class="site-header"><div class="header-inner container"><a class="brand" href="/" aria-label="Ploufragan Handball, accueil"><img src="assets/logo-phb-embleme.webp" alt="" width="60" height="60"><span>PLOUFRAGAN<small>HANDBALL</small></span></a><button class="menu-toggle" aria-controls="navigation" aria-expanded="false"><span class="menu-icon" aria-hidden="true"></span><span class="menu-label">Menu</span></button><nav id="navigation" aria-label="Navigation principale">{nav}<a class="nav-mon-phb" href="mon-phb.html" aria-label="Mon PHB, mon espace personnalisé"{' aria-current="page"' if slug == "mon-phb" else ''}><span class="mon-phb-label">Mon PHB</span></a><a class="nav-registration" href="inscriptions.html"{' aria-current="page"' if slug == "inscriptions" else ''}>Inscriptions <span aria-hidden="true"><svg class="phb-ui-icon phb-ui-arrow" width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false"><path d="M6 3h15v15h-3V8.12L5.12 21 3 18.88 15.88 6H6z"/></svg></span></a></nav></div></header><main id="contenu">{body}</main>{marquee}<footer class="site-footer"><div class="container footer-main"><a class="brand footer-brand" href="/"><img src="assets/logo-phb-embleme.webp" alt="Logo PHB" width="56" height="56"><span>PLOUFRAGAN<small>HANDBALL</small></span></a><div class="footer-contact"><h2>CONTACT</h2><a href="mailto:ploufraganhandball@gmail.com">ploufraganhandball@gmail.com</a><a href="tel:+33636618800">06 36 61 88 00</a></div><div class="footer-links"><h2>ACCÈS RAPIDE</h2><a href="resultats.html">Résultats et championnats</a><a href="boutique.html">Boutique officielle</a><a href="blog.html">Blog</a><a href="galerie.html">Galerie photo</a></div><div class="footer-socials"><h2>RÉSEAUX SOCIAUX</h2><a class="footer-social-link facebook" href="https://www.facebook.com/ploufragan.hb/" target="_blank" rel="noopener noreferrer">{social_icon("facebook", False)}Facebook <svg class="phb-ui-icon phb-ui-arrow" width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false"><path d="M6 3h15v15h-3V8.12L5.12 21 3 18.88 15.88 6H6z"/></svg></a><a class="footer-social-link instagram" href="{INSTAGRAM}" target="_blank" rel="noopener noreferrer">{social_icon("instagram", False)}Instagram <svg class="phb-ui-icon phb-ui-arrow" width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false"><path d="M6 3h15v15h-3V8.12L5.12 21 3 18.88 15.88 6H6z"/></svg></a></div></div><div class="container footer-bottom"><span>© <span id="year">{SITE_CONFIG["copyrightYear"]}</span> Ploufragan Handball</span><nav aria-label="Informations légales"><a href="mentions-legales.html">Mentions légales</a><a href="confidentialite.html">Confidentialité</a></nav><a href="#contenu">Haut de page ↑</a></div></footer></body></html>'''.replace('</head>', '<link rel="stylesheet" href="assets/legendes-preview.css?v=20261008-1"><link rel="stylesheet" href="assets/mon-phb-entry.css?v=20261008-1"><link rel="stylesheet" href="assets/visual-refinements.css?v=20261012-2"><link rel="stylesheet" href="assets/page-controls.css?v=20261005-2"><link rel="stylesheet" href="assets/desktop-density.css?v=20261029-1" media="(min-width:1024px)"><link rel="stylesheet" href="assets/footer.css?v=20261005-3"><link rel="stylesheet" href="assets/match-score.css?v=20261007-1"><link rel="stylesheet" href="assets/site-compact.css?v=20261120-2" media="(min-width:1024px)"><link rel="stylesheet" href="assets/mobile-intro-media.css?v=20261009-1"><link rel="stylesheet" href="assets/card-corners.css?v=20261214-1"><script src="assets/visual-refinements.js?v=20261007-1" defer></script></head>')


def article_date(value):
    date = datetime.fromisoformat(value)
    months = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre")
    return f"{date.day} {months[date.month - 1]} {date.year}"


def article_card(article):
    path = f'articles/{article["slug"]}.html'
    categories = ' · '.join(article.get("categories", []))
    width = article.get("image_width", 1080)
    height = article.get("image_height", 1339)
    return f'''<a class="news-card" href="{escape(path, quote=True)}" data-reveal><div class="news-card-image"><img src="{escape(article['image'], quote=True)}" alt="{escape(article['image_alt'], quote=True)}" width="{width}" height="{height}" loading="lazy" decoding="async"></div><div class="news-card-copy"><p class="eyebrow">{escape(categories)} <span>· <time datetime="{article['date']}">{article_date(article['date'])}</time></span></p><h2>{escape(article['title'])}</h2><p>{escape(article['intro'])}</p><span class="text-link">Lire l’article <svg class="phb-ui-icon phb-ui-arrow" width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false"><path d="M6 3h15v15h-3V8.12L5.12 21 3 18.88 15.88 6H6z"/></svg></span></div></a>'''


def home_news_section(articles):
    latest = sorted(articles, key=lambda article: article["date"], reverse=True)[:3]
    if not latest:
        return ""
    cards = []
    for article in latest:
        path = f'articles/{article["slug"]}.html'
        summary = (article.get("summary") or article["intro"]).strip()
        width = article.get("image_width", 1080)
        height = article.get("image_height", 1339)
        if article.get("layout") == "legends":
            preview = '<img class="home-album-teaser" src="assets/legendes/album-preview.webp" alt="Couverture de l’album des légendes PHB, sans cartes révélées" width="480" height="678" loading="lazy" decoding="async">'
        elif article["slug"] == "histoire-ploufragan-handball":
            preview = '<img src="assets/home-previews/news-history.webp" alt="L’équipe féminine du PHB en 2014, archive du club" width="360" height="225" loading="lazy" decoding="async">'
        else:
            preview = f'<img src="{escape(article["image"], quote=True)}" alt="{escape(article["image_alt"], quote=True)}" width="{width}" height="{height}" loading="lazy" decoding="async">'
        if len(summary) > 110:
            summary = summary[:107].rsplit(" ", 1)[0] + "…"
        cards.append(f'''<article class="home-news-card" data-article="{escape(article['slug'], quote=True)}" data-reveal><div class="home-news-image">{preview}</div><div class="home-news-copy"><time datetime="{article['date']}">{article_date(article['date'])}</time><h3>{escape(article['title'])}</h3><p>{escape(summary)}</p>{button('Lire l’article', path, True)}</div></article>''')
    for gallery in GALLERIES:
        cards.append(f'''<article class="home-news-card home-gallery-card" data-gallery="{escape(gallery['slug'], quote=True)}" data-reveal><div class="home-news-image"><img src="{escape(gallery['cover'], quote=True)}" alt="Match des Seniors masculins 1 du PHB à Pays de Dinan" width="{gallery['cover_width']}" height="{gallery['cover_height']}" loading="lazy" decoding="async"></div><div class="home-news-copy"><time datetime="{gallery['date']}">{article_date(gallery['date'])}</time><h3>{escape(gallery['title'])}</h3><p>{escape(gallery['intro'])}</p>{button('Voir les photos', f"galeries/{gallery['slug']}.html", True)}</div></article>''')
    cards = [card.replace('src="assets/galeries/seniors-1-pays-de-dinan-2026/photo-36.webp"', 'src="assets/home-previews/news-dinan.webp"').replace('width="1656" height="1104"', 'width="360" height="540"').replace('alt="Match des Seniors masculins 1 du PHB à Pays de Dinan"', 'alt="Quatre joueurs du PHB en préparation du match à Pays de Dinan"') if 'data-gallery="seniors-1-pays-de-dinan-2026"' in card else card for card in cards]
    cards.sort(key=lambda card: re.search(r'<time datetime="([^"]+)"', card).group(1), reverse=True)
    cards = [card for card in cards if 'histoire-ploufragan-handball' not in card and 'home-gallery-card' not in card][:1]
    for slug,title,summary,image in [('kalon-2027','Kalon Breizh Cup 2027','Les U13 garçons repartent à Pontivy du 6 au 8 mai. Inscriptions jusqu’au 18 décembre.','assets/kalon-2027.webp'),('stage-ete','Stage d’été PHB 2027','12–16 juillet · Guerlédan · 24 places · U15 puis U13 · 500 €','assets/stage-ete/hero-960.webp')]:
        cards.append(f'<article class="home-news-card" data-reveal><div class="home-news-image"><img src="{image}" alt="{title}" width="960" height="720" loading="lazy"></div><div class="home-news-copy"><time datetime="2026-11-20">20 NOVEMBRE 2026</time><h3>{title}</h3><p>{summary}</p>{button("Découvrir",slug+".html",True)}</div></article>')
    cards.sort(key=lambda card: re.search(r'<time datetime="([^"]+)"', card).group(1), reverse=True)
    for index, card in enumerate(cards):
        src = re.search(r'<img[^>]*\bsrc="([^"]+)"', card).group(1)
        stem = Path(src).stem
        small = f'assets/home-previews/{stem}-480.webp'
        large = f'assets/home-previews/{stem}-960.webp'
        if (ROOT / small).is_file() and (ROOT / large).is_file():
            cards[index] = card.replace(f'src="{src}"', f'src="{small}" srcset="{small} 480w, {large} 960w" sizes="(max-width:850px) calc(100vw - 40px), 30vw"', 1)
    return f'''<section class="container section home-news" aria-labelledby="home-news-title"><div class="section-heading" data-reveal><div><p class="eyebrow">LA VIE DU CLUB</p><h2 id="home-news-title">LES <em>ACTUS DU PHB</em></h2></div><div class="home-news-links"><a class="text-link" href="blog.html">TOUT LE BLOG <svg class="phb-ui-icon phb-ui-arrow" width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false"><path d="M6 3h15v15h-3V8.12L5.12 21 3 18.88 15.88 6H6z"/></svg></a><a class="text-link" href="galerie.html">GALERIES PHOTO <svg class="phb-ui-icon phb-ui-arrow" width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false"><path d="M6 3h15v15h-3V8.12L5.12 21 3 18.88 15.88 6H6z"/></svg></a></div></div><div class="home-news-grid count-{len(cards)}">{''.join(cards)}</div></section>'''


def prefix_article_paths(document):
    def prefix(match):
        url = match.group("url")
        if url.startswith(("#", "/", "http://", "https://", "//", "mailto:", "tel:", "data:")):
            return match.group(0)
        return match.group("attribute") + "../" + url + '"'
    return re.sub(r'(?P<attribute>\b(?:href|src)=")(?P<url>[^\"]+)"', prefix, document)


def finalize_article_document(article, body):
    slug = article["slug"]
    canonical = SITE_URL + f"articles/{slug}.html"
    article_image = SITE_URL + article["og_image"]
    schema = {
        "@context": "https://schema.org", "@type": "BlogPosting",
        "@id": canonical + "#article", "url": canonical, "headline": article["title"],
        "description": article["meta_description"], "datePublished": article["date"],
        "image": article_image, "mainEntityOfPage": {"@id": canonical + "#webpage"}, "inLanguage": "fr-FR",
        "author": ({"@id": ORG_ID} if article["author"] == "Ploufragan Handball" else {"@type": "Person", "name": article["author"]}),
        "publisher": {"@id": ORG_ID},
        "articleSection": article.get("categories", []),
    }
    if article.get("date_modified"):
        schema["dateModified"] = article["date_modified"]
    schema_json = json.dumps(schema, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    extra_head = f'<meta property="article:published_time" content="{article["date"]}"><script type="application/ld+json">{schema_json}</script>'
    if article.get('layout') == 'legends':
        extra_head += '<link rel="stylesheet" href="assets/legendes.css?v=20261008-8"><script src="assets/legendes.js?v=20261008-2" defer></script>'
    document = page(
        f"articles/{slug}", article["title"], body, active="blog",
        description=article["meta_description"], page_title=article["meta_title"],
        social_image=(article["og_image"], article.get("og_width", 1080),
                      article.get("og_height", 1339), article["image_alt"]),
        open_graph_type="article", body_page="blog", extra_head=extra_head,
    )
    return prefix_article_paths(document)


def history_timeline_entry(entry, index):
    paragraphs = ''.join(f'<p>{escape(text)}</p>' for text in entry["text"])
    aside = f'<p class="history-aside">{escape(entry["aside"])}</p>' if entry.get("aside") else ""
    media_items = entry.get("images", [])
    if not media_items and entry.get("image"):
        media_items = [entry]
    figures = []
    for item in media_items:
        source = ""
        if item.get("source_url"):
            source = f' <a href="{escape(item["source_url"], quote=True)}" target="_blank" rel="noopener noreferrer">{escape(item["source_label"])} <svg class="phb-ui-icon phb-ui-arrow" width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false"><path d="M6 3h15v15h-3V8.12L5.12 21 3 18.88 15.88 6H6z"/></svg></a>'
        elif item.get("source_label"):
            source = f' <span>{escape(item["source_label"])}</span>'
        figures.append(f'''<figure class="history-media"><img src="{escape(item['image'], quote=True)}" alt="{escape(item['image_alt'], quote=True)}" width="{item['image_width']}" height="{item['image_height']}" loading="lazy" decoding="async"><figcaption>{escape(item['caption'])}{source}</figcaption></figure>''')
    media = ''.join(figures)
    if len(figures) > 1:
        media = f'<div class="history-media-grid">{media}</div>'
    return f'''<section id="history-step-{index + 1}" class="history-entry history-entry--{"left" if index % 2 == 0 else "right"}" data-reveal><div class="history-marker"><span>{escape(entry['year'])}</span></div><div class="history-card"><p class="eyebrow">ÉTAPE {index + 1:02d}</p><h2>{escape(entry['title'])}</h2><div class="history-copy">{paragraphs}</div>{aside}{media}</div></section>'''


def history_article_page(article):
    history_links = '<nav class="history-jump-links" aria-label="Périodes de l’histoire du club">' + ''.join(f'<a href="#history-step-{i + 1}">{escape(entry["year"])}</a>' for i,entry in enumerate(article['timeline'])) + '</nav>'
    category = ' · '.join(article.get("categories", []))
    intro_paragraphs = ''.join(f'<p>{escape(text)}</p>' for text in article["content"])
    highlights = ''.join(f'<li><strong>{escape(item["value"])}</strong><span>{escape(item["label"])}</span></li>' for item in article["highlights"])
    timeline = ''.join(history_timeline_entry(entry, index) for index, entry in enumerate(article["timeline"]))
    closing = ''.join(f'<p>{escape(text)}</p>' for text in article["closing"])
    sources = ''.join(f'<li><a href="{escape(source["url"], quote=True)}" target="_blank" rel="noopener noreferrer">{escape(source["label"])} <span aria-hidden="true"><svg class="phb-ui-icon phb-ui-arrow" width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false"><path d="M6 3h15v15h-3V8.12L5.12 21 3 18.88 15.88 6H6z"/></svg></span></a></li>' for source in article["sources"])
    facebook_share = 'https://www.facebook.com/sharer/sharer.php?u=' + quote(SITE_URL + f'articles/{article["slug"]}.html', safe='')
    body = f'''<article class="news-article history-article">
      <header class="container article-heading history-heading">
        <nav class="breadcrumb" aria-label="Fil d’Ariane"><a href="/">Accueil</a><span aria-hidden="true">/</span><a href="blog.html">Blog</a><span aria-hidden="true">/</span><span aria-current="page">Histoire du PHB</span></nav>
        <p class="eyebrow">{escape(category)} <span>· 1990 → 2026</span></p>
        <h1>{escape(article['title'])}</h1>
        <p class="article-byline">Publié le <time datetime="{article['date']}">{article_date(article['date'])}</time> · {escape(article['author'])}</p>
        {history_links}
      </header>
      <section class="container history-opening" aria-label="Introduction">
        <div class="history-lead" data-reveal><p class="article-intro">{escape(article['intro'])}</p><div class="article-copy">{intro_paragraphs}</div></div>
        <figure class="history-hero-photo" data-reveal><img src="{escape(article['image'], quote=True)}" alt="{escape(article['image_alt'], quote=True)}" width="{article['image_width']}" height="{article['image_height']}"><figcaption>{escape(article['image_caption'])} <a href="{escape(article['image_source_url'], quote=True)}" target="_blank" rel="noopener noreferrer">{escape(article['image_source_label'])} <svg class="phb-ui-icon phb-ui-arrow" width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false"><path d="M6 3h15v15h-3V8.12L5.12 21 3 18.88 15.88 6H6z"/></svg></a></figcaption></figure>
      </section>
      <ul class="container history-highlights" aria-label="Quatre dates clés">{highlights}</ul>
      <div class="container history-timeline" aria-label="Frise chronologique du Ploufragan Handball">{timeline}</div>
      <section class="container history-closing" data-reveal><p class="eyebrow">ET L’HISTOIRE CONTINUE…</p><h2>LES PROCHAINES PAGES <em>RESTENT À ÉCRIRE</em></h2><div>{closing}</div><nav class="history-related" aria-label="Découvrir le club"><a href="club.html">Le club</a><a href="equipes.html">Les équipes</a><a href="baby-hand.html">Baby Hand</a><a href="seniors-masculins.html">Seniors masculins</a><a href="partenaires.html">Partenaires</a></nav></section>
      <section class="container history-sources" aria-labelledby="history-sources-title"><details><summary id="history-sources-title">Sources et archives consultées</summary><ul>{sources}</ul></details></section>
      <div class="container article-end"><a class="button" href="club.html">Découvrir le club <span aria-hidden="true"><svg class="phb-ui-icon phb-ui-arrow" width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false"><path d="M6 3h15v15h-3V8.12L5.12 21 3 18.88 15.88 6H6z"/></svg></span></a><div class="article-share"><span>Partager l’article</span><a href="{facebook_share}" target="_blank" rel="noopener noreferrer">Facebook <svg class="phb-ui-icon phb-ui-arrow" width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false"><path d="M6 3h15v15h-3V8.12L5.12 21 3 18.88 15.88 6H6z"/></svg></a><button type="button" data-copy-article hidden>Copier le lien</button></div></div>
      <div class="container article-back"><a class="text-link" href="blog.html">← Retour au blog</a></div>
    </article>'''
    return finalize_article_document(article, body)


def article_page(article):
    if article.get('layout') == 'legends':
        paragraphs = ''.join(f'<p>{escape(text)}</p>' for text in article['content'])
        body = f'''<article class="news-article legends-article"><header class="container article-heading"><nav class="breadcrumb" aria-label="Fil d’Ariane"><a href="/">Accueil</a><span aria-hidden="true">/</span><a href="blog.html">Blog</a><span aria-hidden="true">/</span><span aria-current="page">L’album des légendes</span></nav><p class="eyebrow">LA MÉMOIRE DU PHB · COLLECTION 01</p><h1>L’ALBUM DES <em>LÉGENDES</em></h1><p class="article-byline">Publié le <time datetime="{article['date']}">{article_date(article['date'])}</time> · Ploufragan Handball</p></header><div class="container"><div class="legends-intro"><p class="article-intro">{escape(article['intro'])}</p>{paragraphs}</div>{album_html()}</div><div class="container article-back"><a class="text-link" href="blog.html">← Retour au blog</a></div></article>'''
        return finalize_article_document(article, body)
    if article.get("layout") == "timeline":
        return history_article_page(article)
    slug = article["slug"]
    canonical = SITE_URL + f"articles/{slug}.html"
    category = ' · '.join(article.get("categories", []))
    paragraphs = ''.join(f'<p>{escape(text)}</p>' for text in article["content"])
    players = ''.join(
        f'''<figure class="article-player"><a class="article-player-open" href="{escape(player['image'], quote=True)}" data-article-open aria-label="Agrandir le portrait de {escape(player['name'], quote=True)}"><img src="{escape(player['image'], quote=True)}" alt="Portrait de {escape(player['name'], quote=True)} en tenue du PHB" width="1080" height="1339" loading="lazy" decoding="async"></a><figcaption><span>JOUEUR · #{escape(player['number'])} · {escape(player['position'])}</span><strong>{escape(player['name'])}</strong></figcaption></figure>'''
        for player in article["players"]
    )
    coaches = ''.join(
        f'''<figure class="article-player"><a class="article-player-open" href="{escape(person['image'], quote=True)}" data-article-open aria-label="Agrandir le portrait de {escape(person['name'], quote=True)}"><img src="{escape(person['image'], quote=True)}" alt="Portrait de {escape(person['name'], quote=True)}" width="1080" height="1339" loading="lazy" decoding="async"></a><figcaption><span>ENCADREMENT · {escape(person['role'])}</span><strong>{escape(person['name'])}</strong></figcaption></figure>'''
        for person in article["staff"]
    )
    portrait_count = len(article["players"]) + len(article["staff"])
    facebook_share = 'https://www.facebook.com/sharer/sharer.php?u=' + quote(canonical, safe='')
    body = f'''<article class="news-article">
      <header class="container article-heading">
        <nav class="breadcrumb" aria-label="Fil d’Ariane"><a href="/">Accueil</a><span aria-hidden="true">/</span><a href="blog.html">Blog</a><span aria-hidden="true">/</span><span aria-current="page">{escape(article['title'])}</span></nav>
        <p class="eyebrow">{escape(category)} <span>· SAISON {SEASON_DISPLAY}</span></p>
        <h1>{escape(article['title'])}</h1>
        <p class="article-byline">Publié le <time datetime="{article['date']}">{article_date(article['date'])}</time> · {escape(article['author'])}</p>
      </header>
      <div class="container article-feature">
        <div class="article-feature-copy"><p class="article-intro">{escape(article['intro'])}</p><div class="article-copy">{paragraphs}</div></div>
        <section class="article-roster" aria-labelledby="portraits-title">
          <div class="article-roster-heading"><div><p class="eyebrow">{len(article['players'])} JOUEURS · {len(article['staff'])} COACHS</p><h2 id="portraits-title">L’ÉQUIPE <em>EN IMAGES</em></h2></div></div>
          <div class="article-carousel-shell">
            <div class="article-carousel-controls" data-article-controls hidden><button type="button" data-article-prev aria-label="Portrait précédent">←</button><span data-article-count aria-live="polite">1 / {portrait_count}</span><button type="button" data-article-next aria-label="Portrait suivant">→</button></div>
            <div class="article-carousel-track" data-article-carousel tabindex="0" role="region" aria-label="Portraits des joueurs et des coachs, un à la fois">{players}{coaches}</div>
          </div>
          <p class="article-carousel-hint">Sélectionnez un portrait pour l’agrandir.</p>
        </section>
      </div>
      <dialog class="article-lightbox" data-article-lightbox aria-labelledby="article-lightbox-title">
        <button class="article-lightbox-close" type="button" data-lightbox-close aria-label="Fermer le portrait agrandi" autofocus>×</button>
        <div class="article-lightbox-layout"><div class="article-lightbox-media"><img data-lightbox-image alt="" width="1080" height="1339"></div><div class="article-lightbox-info"><p class="eyebrow">SENIORS MASCULINS 1</p><p data-lightbox-meta></p><p class="article-lightbox-title" id="article-lightbox-title" data-lightbox-title></p><div class="article-lightbox-controls"><button type="button" data-lightbox-prev aria-label="Portrait précédent">←</button><span data-lightbox-count aria-live="polite"></span><button type="button" data-lightbox-next aria-label="Portrait suivant">→</button></div></div></div>
      </dialog>
      <div class="container article-end"><a class="button" href="seniors-masculins-1.html">Voir la page de l’équipe <span aria-hidden="true"><svg class="phb-ui-icon phb-ui-arrow" width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false"><path d="M6 3h15v15h-3V8.12L5.12 21 3 18.88 15.88 6H6z"/></svg></span></a><div class="article-share"><span>Partager l’article</span><a href="{facebook_share}" target="_blank" rel="noopener noreferrer">Facebook <svg class="phb-ui-icon phb-ui-arrow" width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false"><path d="M6 3h15v15h-3V8.12L5.12 21 3 18.88 15.88 6H6z"/></svg></a><button type="button" data-copy-article hidden>Copier le lien</button></div></div>
      <div class="container article-back"><a class="text-link" href="blog.html">← Retour au blog</a></div>
    </article>'''
    return finalize_article_document(article, body)


def home_weekend_section(matches, now=None):
    """Show the first upcoming calendar week containing a senior fixture."""
    now = (now or paris_now()).astimezone(PARIS)
    senior_groups = {"seniors-masculins", "seniors-feminines"}
    senior_matches = [match for match in matches if match["group"] in senior_groups]
    fixtures = first_calendar_week(senior_matches)
    current_monday = now.date() - timedelta(days=now.weekday())
    fixture_monday = None
    if fixtures:
        first_day = datetime.fromisoformat(fixtures[0]["date"]).astimezone(PARIS).date()
        fixture_monday = first_day - timedelta(days=first_day.weekday())
    title = "CE <em>WEEK-END</em>" if fixture_monday == current_monday else "PROCHAIN <em>WEEK-END</em>"
    content = (
        f'<div class="matches-grid">{"".join(match_card(match) for match in fixtures)}</div>'
        if fixtures else
        '<p class="home-weekend-empty">Aucun prochain match senior annoncé.</p>'
    )
    return f'<section class="container section home-weekend" aria-labelledby="home-weekend-title"><div class="section-heading" data-reveal><div><p class="eyebrow">PROGRAMME DES SENIORS</p><h2 id="home-weekend-title">{title}</h2></div><a class="text-link" href="resultats.html">Voir les matchs des autres équipes <svg class="phb-ui-icon phb-ui-arrow" width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false"><path d="M6 3h15v15h-3V8.12L5.12 21 3 18.88 15.88 6H6z"/></svg></a></div>{content}</section>'


def next_round_matches(matches):
    """Show each team's next week, including Sunday and staggered phase starts."""
    groups = {}
    for match in sorted(matches, key=lambda m: m['date']):
        club_id = match.get('homeTeamId' if match['clubSide'] == 'home' else 'awayTeamId')
        groups.setdefault((match['category'], club_id), []).append(match)
    return sorted((match for group in groups.values() for match in first_calendar_week(group)),
                  key=lambda m: m['date'])


display_now = paris_now()
score_matches, upcoming, weekend_switch_active = select_score_and_upcoming(
    RESULTS["matches"], display_now
)
HOME_SCORE_PRIORITY = {
    "Seniors feminines": 0,
    "Seniors masculins 1": 1,
    "Seniors masculins 2": 2,
    "U18 garcons": 3,
}
home_score_matches = sorted(
    score_matches,
    key=lambda match: (HOME_SCORE_PRIORITY.get(match["category"], 99), match["date"]),
)
home_scores_title = "SCORES DU <em>WEEK-END</em>" if weekend_switch_active else "DERNIERS <em>RÉSULTATS</em>"
pages={}
next_home_matches = sorted((match for match in HOME_MATCHES["matches"] if datetime.fromisoformat(match["date"]) > display_now), key=lambda match: match["date"])
if next_home_matches:
    rendezvous = next_home_matches[0]
    rendezvous_date = datetime.fromisoformat(rendezvous["date"]).astimezone(PARIS)
    home_next_link = f'<a class="hero-next-link" href="permanences-seniors-masculins.html"><span>PROCHAIN MATCH AU CLUB</span><strong>{rendezvous_date.strftime("%d/%m · %Hh%M")} · {escape(rendezvous["category"])}</strong></a>'
else:
    home_next_link = '<a class="hero-next-link" href="resultats.html#prochains-matchs"><span>PROCHAINS RENDEZ-VOUS</span><strong>Consulter le calendrier des équipes</strong></a>'
home_body = f'''<section class="home-hero container"><div class="hero-copy" data-reveal><p class="eyebrow">SAISON <span>{SEASON_DISPLAY}</span></p><h1>PLOUFRAGAN<br><em>HANDBALL</em></h1><div class="hero-rule"></div><section class="home-labels" aria-label="Labels FFHandball"><div class="home-labels-row"><a href="baby-hand.html" aria-label="Label BabyHand FFHandball : découvrir le Baby Hand"><img src="assets/labels/babyhand.webp" alt="Label BabyHand FFHandball" width="192" height="192" decoding="async"></a><a href="u11-mixte.html" aria-label="Label Hand à 4 FFHandball : découvrir les U11 mixtes"><img src="assets/labels/hand-a-4.webp" alt="Label Hand à 4 FFHandball" width="192" height="192" decoding="async"></a><a href="equipes.html" aria-label="Label Hand à 7 FFHandball : découvrir les équipes"><img src="assets/labels/hand-a-7.webp" alt="Label Hand à 7 FFHandball" width="192" height="192" decoding="async"></a></div></section><p class="hero-social-title">Suivez notre actualité sur les réseaux :</p><div class="hero-socials" aria-label="Réseaux sociaux du club"><a href="https://www.facebook.com/ploufragan.hb/" target="_blank" rel="noopener noreferrer">{social_icon("facebook")}Facebook <b aria-hidden="true"><svg class="phb-ui-icon phb-ui-arrow" width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false"><path d="M6 3h15v15h-3V8.12L5.12 21 3 18.88 15.88 6H6z"/></svg></b></a><a href="{INSTAGRAM}" target="_blank" rel="noopener noreferrer">{social_icon("instagram")}Instagram <b aria-hidden="true"><svg class="phb-ui-icon phb-ui-arrow" width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false"><path d="M6 3h15v15h-3V8.12L5.12 21 3 18.88 15.88 6H6z"/></svg></b></a></div><p class="hero-location">Complexe sportif du Haut-Champ<br><span>22440 Ploufragan</span></p><div class="actions">{button('Les équipes','equipes.html')}{button('Résultats','resultats.html',True)}{button('Essayer / s’inscrire','inscriptions.html',True)}</div>{home_next_link}</div><div class="hero-logo-stage"><div class="hero-intro-media" data-intro-video-stage><picture><source media="(max-width:850px)" srcset="assets/blog/intro-final-mobile.webp"><img src="assets/blog/intro-final.webp" fetchpriority="high" alt="Logo du Ploufragan Handball" width="1280" height="720"></picture><video data-intro-video muted playsinline preload="none" width="1280" height="720" aria-hidden="true"><source data-src="assets/blog/intro.mp4" type="video/mp4"></video><button class="hero-animation-play" type="button" data-home-animation hidden aria-label="Animer le logo du club">▶</button></div></div></section>{home_news_section(ARTICLES)}<section class="container section"><div class="section-heading" data-reveal><div><p class="eyebrow">MISE À JOUR AUTOMATIQUE</p><h2>{home_scores_title}</h2></div><a class="text-link" href="resultats.html">Tous les résultats <svg class="phb-ui-icon phb-ui-arrow" width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false"><path d="M6 3h15v15h-3V8.12L5.12 21 3 18.88 15.88 6H6z"/></svg></a></div><div class="matches-grid">{''.join(match_card(m, pending_score=not m["played"]) for m in home_score_matches[:4])}</div></section>''' + home_weekend_section(upcoming, display_now)
pages["index"]=page("index","Accueil",home_body,extra_head='<link rel="stylesheet" href="assets/home-news.css?v=20261012-2"><link rel="stylesheet" href="assets/home-labels.css?v=20261011-6">',description="Site officiel du Ploufragan Handball : équipes, horaires, résultats, boutique et contact.")
pages["equipes"]=page("equipes","Les équipes",heading("LES <em>ÉQUIPES</em>","Équipes","À Ploufragan, près de Saint-Brieuc, le PHB accueille les enfants dès 3 ans, les jeunes, les seniors et les adultes en loisir. Sélectionnez une catégorie pour découvrir son projet, ses horaires et ses informations pratiques.")+f'<section class="container section after-heading"><div class="teams-grid">{"".join(team_card(g) for g in GROUPS)}</div></section>')

def org_person_card(first, last, key, cards, secret=False):
    display_name = f'{escape(first)} <strong>{escape(last)}</strong>'
    secret_attr = ' data-nathan-secret' if secret else ''
    images = ''.join(f'<button{secret_attr} class="org-coach-image" type="button" data-org-coach-close tabindex="-1" aria-label="Replier la carte de {escape(first + " " + last, quote=True)}"><img src="{escape(image, quote=True)}" alt="{escape(alt, quote=True)}" width="{width}" height="{height}" loading="lazy" decoding="async"></button>' for image, alt, width, height in cards)
    if len(cards) > 1:
        labels = [alt.split(", ", 1)[-1] for _, alt, _, _ in cards]
        images = f'<div class="org-card-carousel" data-org-carousel role="region" aria-roledescription="carrousel" aria-label="Cartes de {escape(first + " " + last, quote=True)}"><div class="org-card-track" data-org-track>{images}</div><div class="org-card-controls"><button type="button" data-org-prev aria-label="Carte précédente" tabindex="-1">←</button><span data-org-position aria-live="polite">1 / {len(cards)}</span><button type="button" data-org-next aria-label="Carte suivante" tabindex="-1">→</button></div><p class="org-card-role" data-org-role data-labels="{escape(json.dumps(labels, ensure_ascii=False), quote=True)}">{escape(labels[0])}</p></div>'
    return f'<button class="org-coach-toggle" type="button" data-org-coach-toggle aria-expanded="false" aria-controls="org-coach-card-{key}"><span>{display_name}</span><span class="org-coach-icon" aria-hidden="true"></span></button><div class="org-coach-panel" id="org-coach-card-{key}" data-org-coach-panel aria-hidden="true"><div>{images}</div></div>'



def team_training(schedule_group, schedule_name=None, staff_key=None):
    role, person = TEAM_STAFF.get(staff_key) or TEAM_STAFF[schedule_group]
    category = CATEGORIES.get(staff_key, {})
    coach_photo = category.get("coachPhoto") if category.get("coachPhotoInline") else None
    if coach_photo:
        coach_name = escape(str(coach_photo["name"]))
        coach_alt = escape(str(coach_photo["alt"]), quote=True)
        coach_src = escape(str(coach_photo["src"]), quote=True)
        coach_width = int(coach_photo["width"])
        coach_height = int(coach_photo["height"])
        additional_coaches = ''.join(
            f'<strong class="team-training-coach-name">{escape(str(name))}</strong>'
            for name in category.get("additionalCoaches", [])
        )
        staff = f'''<div class="team-staff team-staff-coaches"><span>{escape(role)}</span><div class="team-training-coach-list"><div class="org-coach-entry" data-org-coach><button class="org-coach-toggle" type="button" data-org-coach-toggle aria-expanded="false" aria-controls="team-training-coach-card"><span><strong>{coach_name}</strong></span><span class="org-coach-icon" aria-hidden="true"></span></button><div class="org-coach-panel" id="team-training-coach-card" data-org-coach-panel aria-hidden="true"><div><button class="org-coach-image" type="button" data-org-coach-close tabindex="-1" aria-label="Replier la carte de {coach_name}"><img src="{coach_src}" alt="{coach_alt}" width="{coach_width}" height="{coach_height}" loading="lazy" decoding="async"></button></div></div></div>{additional_coaches}</div></div>'''
    elif category.get("staffCards") or CATEGORIES.get(schedule_group, {}).get("staffCards"):
        entries = category.get("staffCards") or CATEGORIES[schedule_group]["staffCards"]
        people = ''
        for index, entry in enumerate(entries):
            if entry.get("src"):
                first, last = entry["name"].rsplit(" ", 1) if " " in entry["name"] else (entry["name"], "")
                card = org_person_card(first, last, f"training-{staff_key or schedule_group}-{index}", [(entry["src"], entry["name"] + ", " + entry["role"], 512, 768)], secret=staff_key == "u18-garcons" and entry["name"] == "Nathan Raoult")
                people += f'<div class="org-coach-entry" data-org-coach>{card}</div>'
            else:
                people += f'<strong>{escape(entry["name"])}</strong>'
        staff = f'<div class="team-staff team-staff-coaches"><span>{escape(role)}</span><div class="team-training-coach-list team-training-coach-list-many">{people}</div></div>'
    else:
        staff = f'<p class="team-staff"><span>{escape(role)}</span><strong>{escape(person)}</strong></p>'
    duty_group = staff_key if staff_key in TEAM_DUTIES else schedule_group
    duties = f'<div class="actions">{button("Permanences de salle", f"permanences-{duty_group}.html")}</div>' if duty_group in TEAM_DUTIES else ''
    return f'''<div class="paper-panel team-training" data-reveal><div class="panel-title"><p class="eyebrow">SAISON {SEASON_DISPLAY}</p><h2>ENTRAÎNEMENTS</h2></div>{schedule(schedule_group, schedule_name)}{staff}{duties}<a class="text-link" href="entrainements.html">Planning complet <svg class="phb-ui-icon phb-ui-arrow" width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false"><path d="M6 3h15v15h-3V8.12L5.12 21 3 18.88 15.88 6H6z"/></svg></a></div>'''


def team_title(name):
    parts = name.upper().split(" ", 1)
    if len(parts) == 1:
        return f"<em>{escape(parts[0])}</em>"
    return f"{escape(parts[0])} <em>{escape(parts[1])}</em>"


def team_detail(slug, name, schedule_group, schedule_name=None, teams=None):
    teams = teams or []
    training = team_training(schedule_group, schedule_name, slug).replace('class="paper-panel team-training"', f'id="training-{slug}" class="paper-panel team-training"')
    registration = f'''<div class="information-panel team-registration" data-reveal><h2>INSCRIPTION & ESSAI</h2><p>Contactez le club en indiquant la catégorie souhaitée.</p><div class="actions">{button('Renseignements', mail('Renseignements ' + name))}{button('Inscriptions', 'inscriptions.html', True)}</div></div>'''
    sidebar_photo = team_sidebar_photo(slug)
    photo_config = CATEGORIES.get(slug, {}).get("pagePhoto", {})
    photo_width = min(420, round(320 * photo_config.get("width", 1) / photo_config.get("height", 1)))
    overview_title = team_title(name)
    overview = f'<div class="team-overview"><p class="eyebrow">L’ÉQUIPE</p><h2>{overview_title}</h2><p>PLOUFRAGAN HANDBALL</p></div>'
    collective = f'<div class="team-collective" style="--team-photo-width:{photo_width}px">{sidebar_photo}{overview}</div>' if sidebar_photo else ""
    if teams:
        competitions = [competition_detail(team) for team in teams]
        upcoming_cards = ''.join(upcoming for _, _, upcoming in competitions)
        scores = ''.join(result for _, result, _ in competitions)
        players = u13_filles_presentation() if slug == "u13-filles" else u18_garcons_presentation() if slug == "u18-garcons" else u15_garcons_presentation() if slug == "u15-garcons" else ''
        players = players.replace('class="container section ', 'class="section team-player-section ')
        photos = youth_match_gallery(slug).replace('class="container section ', 'class="section team-photo-section ') if slug in YOUTH_GALLERIES else ''
        content = f'<div class="team-detail-summary"><div class="team-detail-main">{training}{upcoming_cards}{scores}</div><div class="team-season-stack">{"".join(standings for standings, _, _ in competitions)}</div></div>{collective}{players}{team_coach_card(slug)}{photos}{team_gallery(slug)}{registration}'
    else:
        content = training + category_values(slug) + category_story(slug) + collective + registration
    links = [(f'#training-{slug}', 'Horaires')]
    if slug == 'seniors-feminines':
        links.append(('#senior-female-cards-title', 'Joueuses'))
    if slug in {'u13-filles', 'u18-garcons', 'u15-garcons'}:
        links.append(('#u13-f-cards-title' if slug == 'u13-filles' else f'#{slug[:3]}-cards-title', 'Joueuses' if slug == 'u13-filles' else 'Joueurs'))
    if slug in YOUTH_GALLERIES or slug == 'seniors-feminines':
        links.append((f'#{slug}-gallery-title', 'Photos'))
    icons = {
        'Horaires': '<circle cx="12" cy="12" r="8.5"/><path d="M12 7v5l3 2"/>',
        'Joueurs': '<circle cx="9" cy="8" r="3"/><path d="M3 20v-2a6 6 0 0 1 12 0v2M17 5a3 3 0 0 1 0 6M21 20v-2a6 6 0 0 0-4-5"/>',
        'Photos': '<rect x="3" y="4" width="18" height="16" rx="3"/><circle cx="8" cy="9" r="1.5"/><path d="m4 17 5-5 4 4 3-3 4 4"/>',
    }
    icons['Joueuses'] = icons['Joueurs']
    tabs = ''.join(f'<a href="{url}"><svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{icons[label]}</svg><span>{label}</span></a>' for url,label in links)
    shortcuts = f'<nav class="container page-shortcuts team-shortcuts" aria-label="Accès à l’équipe"><div class="team-shortcut-tabs">{tabs}</div><a class="team-shortcut-trial" href="inscriptions.html#essai"><span>Faire un essai</span><svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14m-6-6 6 6-6 6"/></svg></a></nav>'
    return shortcuts + f'<section class="container team-detail-grid {"has-ranking" if teams else "no-ranking"} after-heading">{content}</section>'


CATEGORY_VALUE_COPY = {
    "baby-hand": ("GRANDIR EN BOUGEANT", "DES JEUX POUR BOUGER",
                  "Les séances prennent la forme de jeux : parcours, ballons et histoires de chevaliers ou de dinosaures. David, Clara, Erwan et Raph accompagnent les enfants dans ces activités."),
    "ecole-de-hand": ("APPRENDRE EN S’AMUSANT", "LES PREMIERS GESTES DU HANDBALL",
                      "Avec Olivier Beaux, les enfants découvrent les passes, les tirs et les règles à travers des jeux et de petits matchs. Contactez le club pour venir essayer."),
}

LOISIRS_STORY = (
    "LE HANDBALL POUR LE PLAISIR",
    "MIXTE, CONVIVIAL ET OUVERT À TOUS",
    "Aurélien encadre le groupe le lundi à Marcel Paul. La séance commence par 30 minutes de renforcement, puis du handball. Le groupe rencontre aussi les équipes loisirs du secteur et partage d’autres activités, comme le rugby touch avec le club local.",
    "assets/photos/loisirs-plouagat-2026.webp",
    1600,
    1200,
    "Rencontre loisirs entre Ploufragan et Plouagat",
)

def category_values(slug):
    if slug not in CATEGORY_VALUE_COPY:
        return ""
    eyebrow, title, copy = CATEGORY_VALUE_COPY[slug]
    return f'<section class="category-values after-heading" data-reveal><p class="eyebrow">{eyebrow}</p><h2>{title}</h2><p>{copy}</p></section>'


def category_story(slug):
    if slug != "loisirs":
        return ""
    eyebrow, title, copy, src, width, height, alt = LOISIRS_STORY
    return f'''<section class="category-story after-heading" data-reveal><div class="category-story-copy"><p class="eyebrow">{eyebrow}</p><h2>{title}</h2><p>{copy}</p></div><figure><img src="{src}" alt="{alt}" width="{width}" height="{height}" loading="lazy" decoding="async"></figure></section>'''


TEAM_PAGE_PHOTOS = {
    slug: (photo["src"], photo["width"], photo["height"], photo["alt"])
    for slug, category in CATEGORIES.items()
    if (photo := category.get("pagePhoto"))
}
TEAM_INTROS = {
    slug: category["publicIntro"]
    for slug, category in CATEGORIES.items() if category.get("publicIntro")
}


def team_page_photo(slug):
    photo = TEAM_PAGE_PHOTOS.get(slug)
    if not photo:
        return ""
    src, width, height, alt = photo
    return f'''<figure class="container team-page-photo after-heading" data-reveal><img src="{src}" alt="{alt}" width="{width}" height="{height}" loading="lazy" decoding="async"></figure>'''


def team_sidebar_photo(slug):
    config = CATEGORIES.get(slug, {}).get("pagePhoto")
    if not config:
        return ""
    src = escape(str(config["src"]), quote=True)
    alt = escape(str(config["alt"]), quote=True)
    width = int(config["width"])
    height = int(config["height"])
    class_name = escape(str(config.get("className", "")), quote=True)
    classes = f'team-sidebar-photo {class_name}'.strip()
    caption = ""
    if config.get("caption"):
        eyebrow = escape(str(config.get("eyebrow", "")))
        caption = f'<figcaption><span>{eyebrow}</span><strong>{escape(str(config["caption"]))}</strong></figcaption>'
    responsive = f' srcset="{escape(config["srcset"], quote=True)}" sizes="(max-width:850px) calc(100vw - 40px), 420px"' if config.get("srcset") else ""
    return f'''<figure class="{classes}" data-reveal><a class="team-photo-enlarge" href="{src}" data-team-photo aria-label="Agrandir : {alt}"><img src="{src}"{responsive} alt="{alt}" width="{width}" height="{height}" loading="lazy" decoding="async"></a>{caption}</figure>'''


def team_coach_card(slug):
    config = CATEGORIES.get(slug, {}).get("coachPhoto")
    if not config or CATEGORIES.get(slug, {}).get("coachPhotoInline"):
        return ""
    src = escape(str(config["src"]), quote=True)
    alt = escape(str(config["alt"]), quote=True)
    name = escape(str(config["name"]))
    role = escape(str(config["role"]))
    width = int(config["width"])
    height = int(config["height"])
    title_id = f"{slug}-coach-title"
    return f'''<section class="team-people team-people-compact" aria-labelledby="{title_id}" data-reveal><div class="team-people-heading"><div><p class="eyebrow">ENCADREMENT</p><h2 id="{title_id}">LE COACH</h2></div></div><div class="team-people-grid"><figure class="team-person-card"><img src="{src}" alt="{alt}" width="{width}" height="{height}" loading="lazy" decoding="async"><figcaption><span>{role}</span><strong>{name}</strong></figcaption></figure></div></section>'''


def team_gallery(slug):
    if slug != "seniors-feminines":
        return ""
    photos = (
        ("assets/equipes/seniors-feminines-groupe-equipe.webp", 900, 1200, "Les seniors féminines du PHB réunies devant le but après le match"),
        ("assets/equipes/seniors-feminines-groupe-club.webp", 900, 1200, "Les seniors féminines du PHB avec les proches et les supporters du club"),
        ("assets/equipes/seniors-feminines-gallery-01.webp", 864, 844,
         "Deux joueuses Seniors féminines du PHB échangent pendant un match"),
        ("assets/equipes/seniors-feminines-gallery-02.webp", 803, 806,
         "Deux joueuses Seniors féminines du PHB s'encouragent sur le terrain"),
    )
    label = "Seniors féminines"
    title = "LES FILLES"
    heading_id = "seniors-feminines-gallery-title"
    total = len(photos)
    slides = ''.join(
        f'<figure class="photo-carousel-slide" data-photo-slide><img src="{src}" alt="{escape(alt, quote=True)}" width="{width}" height="{height}" loading="lazy" decoding="async"><figcaption>{escape(alt)}</figcaption></figure>'
        for src, width, height, alt in photos
    )
    thumbnails = ''.join(
        f'<button class="photo-carousel-thumb" type="button" data-photo-thumb data-photo-index="{index}" aria-label="Afficher la photo {index + 1}"' + (' aria-current="true"' if index == 0 else '') + f'><img src="assets/equipes/thumbs/{Path(src).name}" alt="" width="240" height="156" loading="lazy" decoding="async"></button>'
        for index, (src, width, height, alt) in enumerate(photos)
    )
    return f'''<section class="youth-photo-gallery" aria-labelledby="{heading_id}"><div class="youth-photo-gallery-heading" data-reveal><p class="eyebrow">AU CŒUR DU MATCH</p><h2 id="{heading_id}">{title} <em>EN IMAGES</em></h2></div><div class="photo-carousel" data-photo-carousel data-reveal><div class="photo-carousel-topbar"><span class="photo-carousel-counter" data-photo-count aria-live="polite">1 / {total}</span></div><div class="photo-carousel-track" data-photo-track tabindex="0" role="region" aria-roledescription="carrousel" aria-label="Photos de match des {escape(label, quote=True)}">{slides}</div><div class="photo-carousel-thumbnails-shell"><button class="photo-carousel-thumb-nav is-prev" type="button" data-photo-thumb-prev aria-label="Miniatures précédentes" disabled>←</button><div class="photo-carousel-thumbnails" data-photo-thumbnails aria-label="Miniatures des photos">{thumbnails}</div><button class="photo-carousel-thumb-nav is-next" type="button" data-photo-thumb-next aria-label="Miniatures suivantes">→</button></div><div class="photo-carousel-footer"><div class="photo-carousel-progress" aria-hidden="true"><span data-photo-progress style="--gallery-progress:{100 / max(total, 1):.4f}%"></span></div><div class="photo-carousel-controls"><button type="button" data-photo-prev aria-label="Photo précédente" disabled>←</button><button type="button" data-photo-next aria-label="Photo suivante">→</button></div></div></div></section>'''

for slug,name,title,meta,mark,photo in GROUPS:
    if slug in ("jeunes", "seniors-masculins"):
        continue
    subtitle=TEAM_INTROS.get(slug, meta)
    teams = [team for team in RESULTS["teams"] if team["group"] == slug]
    content = team_detail(slug,name,slug,teams=teams)
    pages[slug]=page(slug,name,heading(team_title(name),name,subtitle,("equipes.html","Équipes"))+content,"equipes")

def youth_card(item):
    slug, name, schedule_name, years, result_label, photo = item
    age = name.split()[0]
    card = CATEGORIES[slug].get("cardPhoto")
    card_photo = (card["src"], card["width"], card["height"]) if card else None
    visual = f'<img class="youth-choice-photo" src="{card_photo[0]}" alt="" width="{card_photo[1]}" height="{card_photo[2]}" loading="lazy" aria-hidden="true">' if card_photo else ""
    training_count = len(CATEGORIES[slug]["training"])
    details = f'{years} · {training_count} entraînement{"s" if training_count > 1 else ""} / semaine'
    return f'''<a class="youth-choice{' has-photo' if card_photo else ''}" href="{slug}.html" data-youth-team="{slug}" data-reveal>{visual}<span class="youth-choice-age">{age}</span><span class="youth-choice-body"><strong>{name}</strong><small>{details}</small></span><span class="youth-choice-arrow" aria-hidden="true"><svg class="phb-ui-icon phb-ui-arrow" width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false"><path d="M6 3h15v15h-3V8.12L5.12 21 3 18.88 15.88 6H6z"/></svg></span></a>'''

pages["jeunes"] = page("jeunes", "Équipes jeunes",
    heading("ÉQUIPES <em>JEUNES</em>", "Équipes jeunes", "À Ploufragan, près de Saint-Brieuc, le parcours jeunes accompagne les U11, U13, U15 et U18 dans leur apprentissage du handball. Chaque équipe dispose de sa page avec ses entraînements, ses matchs et son classement lorsqu’il est publié.", back=("equipes.html", "Équipes")) +
    f'<section class="container section youth-landing after-heading"><div class="youth-landing-heading"><div><p class="eyebrow">SAISON {SEASON_DISPLAY}</p><h2>CHOISIS TON <em>ÉQUIPE</em></h2></div></div><div class="youth-choice-grid">' +
    ''.join(youth_card(item) for item in YOUTH_TEAMS) + '</div></section>', "equipes",
    extra_head='<link rel="stylesheet" href="assets/jeunes.css?v=20260930-1">')


U13_F_PLAYER_CARDS = (
    ("Sarah", "sarah.webp"),
    ("Jade", "jade.webp"),
    ("Elise", "elise.webp"),
    ("Luna", "luna.webp"),
    ("Cylia", "cylia.webp"),
    ("Yaëlle", "yaelle.webp"),
    ("Loelia", "loelia.webp"),
)
U13_F_CARD_BACKS = (
    "ailier-droit.webp",
    "ailier-gauche.webp",
    "arriere-gauche.webp",
    "demi-centre.webp",
    "gardien.webp",
    "pivot.webp",
    "ailier-droit.webp",
)
U13_F_CARD_VERSION = "20260930-3"


def u13_filles_presentation():
    cards = ''.join(
        f'''<div class="player-tile"><button class="senior-player-card u13-f-card" type="button" data-u13-card data-player-name="{escape(name, quote=True)}" aria-pressed="false" aria-label="Afficher la carte de {escape(name, quote=True)}" style="--card-order:{index}"><span class="senior-player-card-inner"><span class="senior-player-card-face senior-player-card-back"><img src="assets/seniors-masculins/cards/back/{back}" alt="" width="640" height="896" loading="lazy" decoding="async"></span><span class="senior-player-card-face senior-player-card-front"><img src="assets/u13-filles/cards/front/{filename}?v={U13_F_CARD_VERSION}" alt="Carte de {escape(name)} avec les U13 filles du Ploufragan Handball" width="450" height="630" loading="lazy" decoding="async"></span></span><span class="senior-player-card-hint" aria-hidden="true">Voir la carte</span></button><span class="player-name">{escape(name)}</span></div>'''
        for index, ((name, filename), back) in enumerate(zip(U13_F_PLAYER_CARDS, U13_F_CARD_BACKS))
    )
    return f'''<section class="container section u13-f-presentation" aria-labelledby="u13-f-cards-title"><div class="section-heading" data-reveal><div><p class="eyebrow">L’ÉQUIPE U13 FILLES</p><h2 id="u13-f-cards-title">LES <em>JOUEUSES</em></h2></div><p class="u13-f-temporary">Les cartes disponibles de l’équipe. Touchez une carte pour découvrir la joueuse.</p></div><div class="u13-f-card-grid" data-reveal>{cards}</div></section>'''


def u18_garcons_presentation():
    players = json.loads((DATA / "u18_players.json").read_text(encoding="utf-8"))
    cards = ''.join(
        f'''<div class="player-tile"><button class="senior-player-card u13-f-card" type="button" data-u13-card data-player-name="{escape(player['name'], quote=True)}" aria-pressed="false" aria-label="Afficher la carte de {escape(player['name'], quote=True)}" style="--card-order:{index}"><span class="senior-player-card-inner"><span class="senior-player-card-face senior-player-card-back"><img src="assets/u18-garcons/cards/back/{player['back']}" alt="" width="{player['back_width']}" height="{player['back_height']}" loading="lazy" decoding="async"></span><span class="senior-player-card-face senior-player-card-front"><img src="assets/u18-garcons/cards/front/{player['file']}" alt="Carte de {escape(player['name'])}, U18 garçons du Ploufragan Handball" width="{player['width']}" height="{player['height']}" loading="lazy" decoding="async"></span></span><span class="senior-player-card-hint" aria-hidden="true">Voir la carte</span></button><span class="player-name">{escape(player['name'])}</span></div>'''
        for index, player in enumerate(players)
    )
    return f'''<section class="container section u13-f-presentation u18-card-presentation" aria-labelledby="u18-cards-title"><div class="section-heading" data-reveal><div><p class="eyebrow">L’ÉQUIPE U18 GARÇONS</p><h2 id="u18-cards-title">LES <em>JOUEURS</em></h2></div><p class="player-instruction">Touchez une carte pour découvrir le joueur.</p></div><div class="u13-f-card-grid" data-reveal>{cards}</div></section>'''


def u15_garcons_presentation():
    players = json.loads((DATA / "u15_players.json").read_text(encoding="utf-8"))
    cards = ''.join(
        f'''<div class="player-tile"><button class="senior-player-card u13-f-card" type="button" data-u13-card data-player-name="{escape(player['name'], quote=True)}" aria-pressed="false" aria-label="Afficher la carte de {escape(player['name'], quote=True)}" style="--card-order:{index}"><span class="senior-player-card-inner"><span class="senior-player-card-face senior-player-card-back"><img src="assets/u18-garcons/cards/back/{player['back']}" alt="" width="{player['back_width']}" height="{player['back_height']}" loading="lazy" decoding="async"></span><span class="senior-player-card-face senior-player-card-front"><img src="assets/u15-garcons/cards/front/{player['file']}" alt="Carte de {escape(player['name'])}, U15 garçons du Ploufragan Handball" width="{player['width']}" height="{player['height']}" loading="lazy" decoding="async"></span></span><span class="senior-player-card-hint" aria-hidden="true">Voir la carte</span></button><span class="player-name">{escape(player['name'])}</span></div>'''
        for index, player in enumerate(players)
    )
    return f'''<section class="container section u13-f-presentation u18-card-presentation" aria-labelledby="u15-cards-title"><div class="section-heading" data-reveal><div><p class="eyebrow">L’ÉQUIPE U15 GARÇONS</p><h2 id="u15-cards-title">LES <em>JOUEURS</em></h2></div><p class="player-instruction">Touchez une carte pour découvrir le joueur.</p></div><div class="u13-f-card-grid" data-reveal>{cards}</div></section>'''


def youth_match_gallery(slug):
    config = YOUTH_GALLERIES.get(slug)
    if not config:
        return ""
    albums = config.get("albums", [config])
    return "".join(team_match_album(slug, album, index) for index, album in enumerate(albums))


def team_match_album(slug, config, album_index):
    label = str(config["label"])
    photos = [dict(photo,
        src=photo.get("src") or f"assets/{slug}/gallery/{photo['file']}",
        thumb=photo.get("thumb") or f"assets/{slug}/gallery/thumbs/{photo['file']}")
        for photo in config["photos"]]
    slides = ''.join(
        f'<figure class="photo-carousel-slide" data-photo-slide><img src="{photo["src"]}" alt="{escape(label, quote=True)} du PHB en match, photo {index + 1}" width="{int(photo["width"])}" height="{int(photo["height"])}" loading="lazy" decoding="async"><figcaption>{escape(label)} du PHB en match</figcaption></figure>'
        for index, photo in enumerate(photos)
    )
    thumbnail_items = []
    for index, photo in enumerate(photos):
        aria_current = ' aria-current="true"' if index == 0 else ''
        thumbnail_items.append(
            f'<button class="photo-carousel-thumb" type="button" data-photo-thumb data-photo-index="{index}" aria-label="Afficher la photo {index + 1}"{aria_current}><img src="{photo["thumb"]}" alt="" width="240" height="156" loading="lazy" decoding="async"></button>'
        )
    thumbnails = ''.join(thumbnail_items)
    total = len(photos)
    title = escape(config.get("title", label).upper())
    album_date = f'<time datetime="{config["date"]}">{article_date(config["date"])}</time>' if config.get("date") else "Date non renseignée"
    heading_id = f"{slug}-gallery-title" + (f"-{album_index + 1}" if album_index else "")
    credit = ""
    if config.get("source"):
        credit = f'<p class="gallery-credit">Photos · <a href="{escape(config["source"], quote=True)}" target="_blank" rel="noopener noreferrer">Arbodphoto ↗</a></p>'
    elif config.get("credit_note"):
        credit = f'<p class="gallery-credit">{escape(config["credit_note"])}</p>' 
    return f'''<section class="container section youth-photo-gallery" aria-labelledby="{heading_id}"><div class="youth-photo-gallery-heading" data-reveal><p class="eyebrow">{escape(label)} · {album_date}</p><h2 id="{heading_id}">{title}</h2></div><div class="photo-carousel" data-photo-carousel data-reveal><div class="photo-carousel-topbar"><span class="photo-carousel-counter" data-photo-count aria-live="polite">1 / {total}</span></div><div class="photo-carousel-track" data-photo-track tabindex="0" role="region" aria-roledescription="carrousel" aria-label="Photos de match des {escape(label, quote=True)}">{slides}</div><div class="photo-carousel-thumbnails-shell"><button class="photo-carousel-thumb-nav is-prev" type="button" data-photo-thumb-prev aria-label="Miniatures précédentes" disabled>←</button><div class="photo-carousel-thumbnails" data-photo-thumbnails aria-label="Miniatures des photos">{thumbnails}</div><button class="photo-carousel-thumb-nav is-next" type="button" data-photo-thumb-next aria-label="Miniatures suivantes">→</button></div><div class="photo-carousel-footer"><div class="photo-carousel-progress" aria-hidden="true"><span data-photo-progress style="--gallery-progress:{100 / max(total, 1):.4f}%"></span></div><div class="photo-carousel-controls"><button type="button" data-photo-prev aria-label="Photo précédente" disabled>←</button><button type="button" data-photo-next aria-label="Photo suivante">→</button></div></div></div>{credit}</section>'''

for youth in YOUTH_TEAMS:
    slug, name, schedule_name, years, result_label, photo = youth
    teams = [team for team in RESULTS["teams"] if team["label"] == result_label]
    team_heading = team_title(name)
    body = heading(team_heading, name, TEAM_INTROS[slug], back=("jeunes.html", "Équipes jeunes"))
    body += team_detail(slug, name, "jeunes", schedule_name, teams)
    gallery_head = '<link rel="stylesheet" href="assets/youth-galleries.css?v=20260930-1">' if slug in YOUTH_GALLERIES else ''
    inline_coach_head = ('<link rel="stylesheet" href="assets/club.css?v=20261005-20">'
                         '<script src="assets/club.js?v=20261005-2" defer></script>') if CATEGORIES[slug].get("coachPhotoInline") else ''
    u13_cards_head = ('<link rel="stylesheet" href="assets/u13-filles.css?v=20260930-3">'
                      '<script src="assets/u13-filles.js?v=20261005-1" defer></script>') if slug in {"u13-filles", "u18-garcons", "u15-garcons"} else ''
    if slug in {"u18-garcons", "u15-garcons"}:
        u13_cards_head += '<link rel="stylesheet" href="assets/u18-garcons.css?v=20261005-2">'
    pages[slug] = page(slug, name, body, "equipes",
        f"{name} du Ploufragan Handball près de Saint-Brieuc : entraînements et classement {SEASON}.",
        extra_head=gallery_head + inline_coach_head + u13_cards_head)


SENIOR_MEN = [
    ("seniors-masculins-1", "Équipe 1", "Seniors masculins 1"),
    ("seniors-masculins-2", "Équipe 2", "Seniors masculins 2"),
]

SENIOR_PLAYER_CARD_FRONTS = {
    "Nathan Raoult": "01-nathan-raoult.webp",
    "Emmanuel Pol": "02-emmanuel-pol.webp",
    "Guillaume Chevalier": "03-guillaume-chevalier.webp",
    "Morgan Pion": "04-morgan-pion.webp",
    "David Imbaud": "05-david-imbaud.webp",
    "Pierre-Yves Boivin": "06-pierre-yves-boivin.webp",
    "Joshua Eloy": "07-joshua-eloy.webp",
    "Jean Boizard": "08-jean-boizard.webp",
    "Darine Exurville": "09-darine-exurville.webp",
    "Erwan Rouxel": "10-erwan-rouxel.webp",
    "Nicolas Le Roy": "11-nicolas-le-roy.webp",
    "Arnaud Boulaire": "12-arnaud-boulaire.webp",
    "Max Le Mezec": "13-max-le-mezec.webp",
    "Hugo Azevedo Mesquita": "14-hugo-azevedo-mesquita.webp",
}

SENIOR_POSITIONS = [
    ("gardien", "GB", "Gardien", 50, 24.5),
    ("ailier-gauche", "AG", "Ailier gauche", 26.4, 30.5),
    ("ailier-droit", "AD", "Ailier droit", 73.6, 30.7),
    ("pivot", "P", "Pivot", 50, 42),
    ("arriere-gauche", "ARG", "Arrière gauche", 32.6, 54.7),
    ("arriere-droit", "ARD", "Arrière droit", 67.4, 54.7),
    ("demi-centre", "DC", "Demi-centre", 50, 64.8),
]


def senior_player_card_experience(female=False):
    if female:
        article = {"players": json.loads((DATA / "senior_female_players.json").read_text(encoding="utf-8"))}
    else:
        article = next(item for item in ARTICLES if item["slug"] == "presentation-seniors-masculins-1")
        player_names = {player["name"] for player in article["players"]}
        if player_names != set(SENIOR_PLAYER_CARD_FRONTS):
            missing = player_names.symmetric_difference(SENIOR_PLAYER_CARD_FRONTS)
            raise ValueError(f"Cartes joueurs seniors incomplètes ou inconnues : {sorted(missing)}")
    plural = "joueuses" if female else "joueurs"
    singular = "joueuse" if female else "joueur"
    team_label = "FÉMININES" if female else "MASCULINS 1"

    hotspots = []
    position_overlays = []
    templates = []
    for position_id, abbreviation, label, x, y in SENIOR_POSITIONS:
        if female:
            label = {"Gardien": "Gardienne", "Ailier gauche": "Ailière gauche", "Ailier droit": "Ailière droite", "Arrière droit": "Arrière droite"}.get(label, label)
        players = [player for player in article["players"] if player["position"] == label]
        if not players and not female:
            raise ValueError(f"Aucun joueur senior au poste {label}")
        control_label = f"Voir les {plural} au poste {label}"
        hotspots.append(
            f'<button class="senior-position-hotspot" type="button" data-player-position="{position_id}" '
            f'style="--position-x:{x}%;--position-y:{y}%" aria-controls="senior-player-stage" '
            f'aria-pressed="false" aria-label="{escape(control_label, quote=True)}">'
            f'<span aria-hidden="true">{abbreviation}</span></button>'
        )
        position_overlays.append(
            f'<img class="senior-position-overlay" data-position-overlay="{position_id}" '
            f'src="assets/seniors-masculins/positions/{position_id}.webp?v=20260927-exact" alt="" width="1536" height="1024" '
            f'decoding="async" aria-hidden="true">'
        )
        cards = []
        back = f"assets/seniors-masculins/cards/back/{position_id}.webp"
        for index, player in enumerate(players):
            front = f"assets/seniors-feminines/cards/front/{player['file']}" if female else f"assets/seniors-masculins/cards/front/{SENIOR_PLAYER_CARD_FRONTS[player['name']]}"
            name = escape(player["name"])
            card_description = f"Carte de {name}, #{escape(player['number'])}, {escape(label)}"
            cards.append(
                f'<button type="button" class="senior-player-card" data-player-card aria-pressed="false" '
                f'data-player-name="{escape(player["name"], quote=True)}" style="--card-order:{index}" '
                f'aria-label="Afficher le recto de la carte de {escape(player["name"], quote=True)}">'
                f'<span class="senior-player-card-inner">'
                f'<span class="senior-player-card-face senior-player-card-back"><img src="{back}" alt="" width="640" height="896" loading="lazy" decoding="async"></span>'
                f'<span class="senior-player-card-face senior-player-card-front"><img src="{front}" alt="{escape(card_description, quote=True)}" width="640" height="{960 if female else 896}" loading="lazy" decoding="async"></span>'
                f'</span><span class="senior-player-card-hint" aria-hidden="true">Sélectionner pour retourner</span></button>'
            )
        player_word = singular if len(players) == 1 else plural
        empty_note = '<p class="senior-position-noscript">Aucune carte disponible pour ce poste pour le moment.</p>' if not players else ''
        templates.append(
            f'<template data-position-template="{position_id}"><div class="senior-position-selection">'
            f'<div class="senior-position-selection-heading"><p class="eyebrow">POSTE · {abbreviation}</p>'
            f'<h3>{escape(label)}</h3><p>{len(players)} {player_word} · cartes {SEASON_DISPLAY}</p></div>'
            f'<div class="senior-position-deck">{"".join(cards)}</div>{empty_note}</div></template>'
        )

    fallback = ('<div class="senior-female-nojs">' + ''.join(
        f'<figure><img src="assets/seniors-feminines/cards/front/{player["file"]}" alt="{escape(player["name"], quote=True)}, numéro {player["number"]}, {escape(player["position"], quote=True)}" width="640" height="960" loading="lazy"><figcaption>{escape(player["name"])} · #{player["number"]}</figcaption></figure>'
        for player in article["players"]) + '</div>') if female else '<p class="senior-position-noscript">Les portraits et les postes restent disponibles dans <a href="articles/presentation-seniors-masculins-1.html">la présentation de l’équipe</a>.</p>'
    return f'''<section class="section senior-position-showcase" data-player-position-showcase>
      <div class="section-heading senior-position-heading"><div><p class="eyebrow">EFFECTIF SENIORS {team_label}</p><h2 id="{'senior-female-cards-title' if female else 'senior-male-cards-title'}">CHOISIS UN POSTE, <em>RÉVÈLE LES {plural.upper()}</em></h2></div><p>Sélectionne un poste du terrain, puis chaque carte pour révéler les {plural}.</p></div>
      <div class="senior-position-experience">
        <div class="senior-position-court" data-reveal>
          <img class="senior-position-base" src="assets/seniors-masculins/terrain.webp?v=20260927-exact" alt="Terrain de handball avec les sept postes de jeu : gardien, ailiers, arrières, pivot et demi-centre" width="1536" height="1024" loading="lazy" decoding="async">
          {"".join(position_overlays)}
          <div class="senior-position-hotspots">{"".join(hotspots)}</div>
        </div>
        <div class="senior-player-stage" id="senior-player-stage" data-player-stage tabindex="-1" aria-live="polite" aria-label="Cartes des {plural}">
          <div class="senior-player-stage-placeholder"><span class="senior-player-stage-emblem" aria-hidden="true"><img src="assets/seniors-masculins/logo-phb-glow.webp" alt="" width="480" height="480" loading="lazy" decoding="async"></span><p class="eyebrow">COMPOSE TON SEPT</p><h3>CHOISIS UN POSTE</h3><p>Les cartes correspondantes seront distribuées ici.</p></div>
        </div>
      </div>
      {"".join(templates)}
      <noscript>{fallback}</noscript>
    </section>'''


def senior_coaches_section():
    coaches = (
        ("assets/seniors-masculins/coachs/guillaume-michel.webp",
         "Guillaume Michel, dit Guigui, coach des Seniors masculins du Ploufragan Handball",
         "Guillaume Michel", "« Guigui »"),
        ("assets/seniors-masculins/coachs/jerome-quemener.webp",
         "Jérôme Quemener, dit Jay, coach des Seniors masculins du Ploufragan Handball",
         "Jérôme Quemener", "« Jay »"),
    )
    cards = ''.join(
        f'<figure class="team-person-card"><img src="{src}" alt="{alt}" width="1024" height="1536" loading="lazy" decoding="async"><figcaption><span>Coach Seniors masculins</span><strong>{name}</strong><small>{nickname}</small></figcaption></figure>'
        for src, alt, name, nickname in coaches
    )
    return f'''<section class="team-people senior-coaches" aria-labelledby="senior-coaches-title" data-reveal><div class="team-people-heading"><div><p class="eyebrow">AU BORD DU TERRAIN</p><h2 id="senior-coaches-title">LE STAFF <em>SENIORS</em></h2></div><p>Deux coachs, une même ambition pour accompagner les équipes masculines.</p></div><div class="team-people-grid">{cards}</div></section>'''

senior_choices = []
for slug, name, result_label in SENIOR_MEN:
    team = next(team for team in RESULTS["teams"] if team["label"] == result_label)
    number = name[-1]
    senior_choices.append(f'''<a class="youth-choice senior-choice" href="{slug}.html" data-reveal><span class="youth-choice-age">0{number}</span><span class="youth-choice-body"><small>{escape(team["pool"])}</small><strong>{name}</strong></span><span class="youth-choice-arrow" aria-hidden="true"><svg class="phb-ui-icon phb-ui-arrow" width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false"><path d="M6 3h15v15h-3V8.12L5.12 21 3 18.88 15.88 6H6z"/></svg></span></a>''')
    body = heading(f"SENIORS MASCULINS <em>{number}</em>", result_label, TEAM_INTROS[slug],
                   back=("seniors-masculins.html", "Seniors masculins"))
    body += team_detail(slug, result_label, "seniors-masculins", teams=[team])
    body += '<link rel="stylesheet" href="assets/youth-galleries.css?v=20260930-1">'
    if slug == "seniors-masculins-1":
        body += f'''<section class="container team-article-entry" data-reveal><div><p class="eyebrow">PORTRAITS {SEASON_DISPLAY}</p><h2>DÉCOUVRIR LES <em>JOUEURS ET LE STAFF</em></h2><p>Retrouvez les portraits, les postes et l’encadrement de l’équipe première.</p></div>{button("Voir la présentation", "articles/presentation-seniors-masculins-1.html", True)}</section>'''
    pages[slug] = page(slug, result_label, body, "equipes",
        f"{result_label} du Ploufragan Handball près de Saint-Brieuc : entraînements, dernier résultat et classement {SEASON}.")

pages["seniors-masculins"] = page(
    "seniors-masculins", "Seniors masculins",
    heading("SENIORS <em>MASCULINS</em>", "Seniors masculins", "Équipes 1 et 2",
            back=("equipes.html", "Équipes")) +
    '<section class="container senior-landing after-heading">' +
    team_training("seniors-masculins") +
    f'<div class="senior-landing-choices"><div class="senior-landing-heading"><p class="eyebrow">SAISON {SEASON_DISPLAY}</p><h2>LES DEUX <em>ÉQUIPES</em></h2></div><div class="senior-choice-grid">' +
    ''.join(senior_choices) + '</div></div>' +
    senior_coaches_section() +
    senior_player_card_experience() +
    '<div class="senior-duty-entry" data-reveal><div><p class="eyebrow">TOUTES LES ÉQUIPES</p><h2>PERMANENCES <em>DE SALLE</em></h2><p>Les prochains week-ends, les responsables et tous les matchs à domicile annoncés par FFHandball.</p></div>' +
    button('Voir le planning', 'permanences-seniors-masculins.html') + '</div></section>', "equipes",
    f"Seniors masculins du Ploufragan Handball : horaires d’entraînement et accès aux deux équipes engagées en {SEASON}.")

# Reuse the seniors’ court and card interactions for the women’s supplied portraits.
pages["seniors-feminines"] = pages["seniors-feminines"].replace(
    '<section class="youth-photo-gallery"', senior_player_card_experience(female=True) + '<section class="youth-photo-gallery"', 1
).replace('</head>', '<link rel="stylesheet" href="assets/youth-galleries.css?v=20260930-1"><link rel="stylesheet" href="assets/seniors-feminines-cards.css?v=20261012-1"><link rel="stylesheet" href="assets/player-card-zoom.css?v=20261005-2"><script src="assets/player-card-zoom.js?v=20261005-2" defer></script></head>')

MONTHS_FR = ("", "JANVIER", "FÉVRIER", "MARS", "AVRIL", "MAI", "JUIN", "JUILLET", "AOÛT", "SEPTEMBRE", "OCTOBRE", "NOVEMBRE", "DÉCEMBRE")
for duty_group, duty_label in (("seniors-masculins", "Seniors masculins"),
                               ("seniors-feminines", "Seniors féminines"),
                               ("u18-garcons", "U18 garçons")):
    duty_data = TEAM_DUTIES[duty_group]
    duty_slug = f"permanences-{duty_group}"
    today_local = datetime.now(ZoneInfo("Europe/Paris")).date()
    upcoming_duties = [item for item in duty_data["dates"]
                       if datetime.fromisoformat(item["date"]).date() + timedelta(days=1) >= today_local]
    upcoming_duty_dates = {item["date"] for item in upcoming_duties}
    matches_by_duty_day = {}
    matches_without_duty = []
    for home_match in HOME_MATCHES["matches"]:
        match_day = datetime.fromisoformat(home_match["date"]).date()
        weekend_day = match_day - timedelta(days=1) if match_day.weekday() == 6 else match_day
        if weekend_day + timedelta(days=1) < today_local:
            continue
        if weekend_day.isoformat() in upcoming_duty_dates:
            matches_by_duty_day.setdefault(weekend_day.isoformat(), []).append(home_match)
        else:
            matches_without_duty.append(home_match)

    senior_duty_months = {}
    for duty in upcoming_duties:
        duty_date = datetime.fromisoformat(duty["date"])
        senior_duty_months.setdefault((duty_date.year, duty_date.month), []).append(duty)
    senior_duty_sections = []
    for (year, month), duties in senior_duty_months.items():
        rows = []
        for duty in duties:
            day = datetime.fromisoformat(duty["date"]).day
            if duty["responsables"]:
                names = ''.join(f'<li>{escape(name)}</li>' for name in duty["responsables"])
                volunteer_cta = ""
            else:
                names = '<li class="duty-volunteer-label">Volontaires recherchés</li>'
                volunteer_subject = quote(f"Volontaire permanence du {day} {MONTHS_FR[month].lower()} {year}")
                volunteer_cta = f'<a class="duty-volunteer-button" href="mailto:ploufraganhandball@gmail.com?subject={volunteer_subject}">Je me propose <span aria-hidden="true"><svg class="phb-ui-icon phb-ui-arrow" width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false"><path d="M6 3h15v15h-3V8.12L5.12 21 3 18.88 15.88 6H6z"/></svg></span></a>'
            match_count = len(matches_by_duty_day.get(duty["date"], []))
            if match_count:
                match_label = "match à domicile" if match_count == 1 else "matchs à domicile"
                match_total = f'<div class="duty-match-total"><strong>{match_count:02d}</strong><span>{match_label}</span></div>'
            else:
                match_total = '<div class="duty-match-total is-pending"><span>Calendrier à venir</span></div>'
            rows.append(f'<li class="duty-row"><time datetime="{duty["date"]}"><strong>{day:02d}</strong><span>{MONTHS_FR[month][:3]}</span></time><div class="duty-row-content"><ul aria-label="Responsables de salle du {day} {MONTHS_FR[month].lower()} {year}">{names}</ul>{match_total}{volunteer_cta}</div></li>')
        senior_duty_sections.append(f'<section class="duty-month" aria-label="{MONTHS_FR[month].title()} {year}" data-reveal><header><h2>{MONTHS_FR[month]} <em>{year}</em></h2><span>{len(duties)} date{"s" if len(duties) > 1 else ""}</span></header><ol>{"".join(rows)}</ol></section>')

    unmatched_by_weekend = {}
    for match in matches_without_duty:
        match_day = datetime.fromisoformat(match["date"]).date()
        weekend_day = match_day - timedelta(days=1) if match_day.weekday() == 6 else match_day
        unmatched_by_weekend.setdefault(weekend_day, 0)
        unmatched_by_weekend[weekend_day] += 1
    unmatched_rows = ''.join(f'<li><time datetime="{weekend.isoformat()}">{weekend.day} {MONTHS_FR[weekend.month].lower()} {weekend.year}</time><strong>{count:02d}</strong><span>{"match à domicile" if count == 1 else "matchs à domicile"}</span></li>' for weekend, count in sorted(unmatched_by_weekend.items()))
    unmatched_block = (f'<section class="duty-extra" data-reveal><p class="eyebrow">APPEL AUX VOLONTAIRES</p><h2>DATE À <em>COUVRIR</em></h2><p>FFHandball annonce un ou plusieurs matchs à domicile sur une date qui ne possède pas encore de responsables.</p><ul class="duty-extra-counts">{unmatched_rows}</ul><a class="button duty-extra-action" href="mailto:ploufraganhandball@gmail.com?subject=Volontaire%20permanence%20de%20salle">Je me propose <span aria-hidden="true"><svg class="phb-ui-icon phb-ui-arrow" width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false"><path d="M6 3h15v15h-3V8.12L5.12 21 3 18.88 15.88 6H6z"/></svg></span></a></section>') if unmatched_rows else ''

    pages[duty_slug] = page(
        duty_slug, f"Permanences de salle · {duty_label}",
        heading("PERMANENCES <em>À DOMICILE</em>", "Permanences à domicile",
                f"{duty_label} : responsables des prochains week-ends de permanence pour les matchs à domicile de toutes les équipes.",
                back=(f"{duty_group}.html", duty_label)) +
        f'<section class="container duty-page after-heading"><div class="duty-month-grid">{"".join(senior_duty_sections)}</div>{unmatched_block}<div class="duty-note" data-reveal><strong>À SAVOIR</strong><p>Pour chaque date : table de marque, ordinateur et responsable de salle. Buvette ou arbitrage selon les besoins. Le nombre de matchs à domicile vient des calendriers FFHandball et se complète à mesure de leur publication. Les week-ends terminés disparaissent automatiquement.</p></div></section>',
        "equipes")

locations='''<div class="location-list" id="salles"><article data-reveal><span class="location-number">01</span><div><h2>HOËDIC / BELLE-ÎLE</h2><p>Complexe sportif du Haut-Champ<br>Allée des Glénan · 22440 Ploufragan</p><a class="map-link" href="https://www.google.com/maps/search/?api=1&amp;query=Complexe+sportif+du+Haut-Champ+All%C3%A9e+des+Gl%C3%A9nan+22440+Ploufragan" target="_blank" rel="noopener noreferrer">Itinéraire Google Maps <span aria-hidden="true"><svg class="phb-ui-icon phb-ui-arrow" width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false"><path d="M6 3h15v15h-3V8.12L5.12 21 3 18.88 15.88 6H6z"/></svg></span></a></div></article><article data-reveal><span class="location-number">02</span><div><h2>MARCEL PAUL</h2><p>Complexe sportif Marcel Paul<br>13 rue de Merlet · 22440 Ploufragan</p><p class="muted">Entraînements loisirs · lundi, 20h30–22h</p><a class="map-link" href="https://www.google.com/maps/search/?api=1&amp;query=Complexe+sportif+Marcel+Paul+13+rue+de+Merlet+22440+Ploufragan" target="_blank" rel="noopener noreferrer">Itinéraire Google Maps <span aria-hidden="true"><svg class="phb-ui-icon phb-ui-arrow" width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false"><path d="M6 3h15v15h-3V8.12L5.12 21 3 18.88 15.88 6H6z"/></svg></span></a></div></article><article data-reveal><span class="location-number">03</span><div><h2>TRÉGUEUX</h2><p>Salle de motricité de l’école Pasteur</p><p class="muted">Baby Hand · mercredi, 10h–11h</p><a class="map-link" href="https://www.google.com/maps/search/?api=1&amp;query=Salle+de+motricit%C3%A9+de+l%27%C3%A9cole+Pasteur+Tr%C3%A9gueux" target="_blank" rel="noopener noreferrer">Itinéraire Google Maps <span aria-hidden="true"><svg class="phb-ui-icon phb-ui-arrow" width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false"><path d="M6 3h15v15h-3V8.12L5.12 21 3 18.88 15.88 6H6z"/></svg></span></a></div></article></div>'''
training_heading_media = heading_video(
    "assets/videos/entrainements-animation.mp4",
    "assets/videos/entrainements-animation-first.webp",
    "data-training-logo-video",
    "training-intro-media",
)
training_body = heading(
    "LES <em>ENTRAÎNEMENTS</em>",
    "Entraînements",
    css_class="animated-heading training-heading",
    extra=training_heading_media,
) + f'''<section class="container section after-heading"><div class="schedule-tools" data-reveal><p>Planning {SEASON} · {len(SCHEDULE)} catégories</p>{button('Télécharger le planning',PLANNING_ASSET,True)}</div><div class="paper-panel full-schedule" data-reveal><div class="schedule-filter" data-schedule-filter hidden><span class="schedule-filter-title" id="schedule-filter-title">Trouver mon horaire</span><div class="schedule-choice"><button class="schedule-filter-trigger" type="button" data-schedule-trigger aria-expanded="false" aria-haspopup="listbox" aria-controls="schedule-options" aria-labelledby="schedule-filter-title schedule-selected"><span id="schedule-selected" data-schedule-selected>Toutes les catégories</span><span class="schedule-chevron" aria-hidden="true">⌄</span></button><div class="schedule-options" id="schedule-options" data-schedule-options role="listbox" aria-label="Catégories d’entraînement" hidden><button type="button" class="schedule-option" role="option" data-schedule-value="" aria-selected="true">Toutes les catégories</button>{''.join(f'<button type="button" class="schedule-option" role="option" data-schedule-value="{escape(name, quote=True)}" aria-selected="false">{escape(name)}</button>' for name, _, _ in SCHEDULE)}</div></div><span data-schedule-count aria-live="polite">{len(SCHEDULE)} catégories affichées</span></div>{schedule()}<div class="schedule-notes"><p>F : filles · G : garçons</p><p>Hoëdic et Belle-Île : complexe sportif du Haut-Champ, 22440 Ploufragan.<br>Marcel Paul : 13 rue de Merlet, 22440 Ploufragan.<br>Trégueux : salle de motricité de l’école Pasteur.</p></div></div></section>''' + '<section class="container section"><div class="section-heading"><h2>LES <em>SALLES</em></h2></div>' + locations + '</section>'
pages["entrainements"]=page("entrainements","Les entraînements",training_body)

from scripts.college_page import college_body
pages["handball-college"] = page(
    "handball-college", "Section handball au collège", college_body(),
    extra_head='<link rel="stylesheet" href="assets/handball-college.css?v=20261007-1">',
)

ORG_EMAILS = {
    "sponsor": "jay.quemener@gmail.com",
    "comm": "erwan17rouxel@gmail.com",
    "buvette": "Jeromelejoly60@gmail.com",
    "boutik": "laetitia.helie.jeunesse@gmail.com",
}

def org_contact(area, title):
    address = ORG_EMAILS.get(area, "ploufraganhandball@gmail.com")
    href = f'mailto:{address}?subject={quote("Contact " + title)}'
    return f'<a class="button org-contact" href="{escape(href, quote=True)}" aria-label="Contacter {escape(title, quote=True)} par e-mail">CONTACTER <span aria-hidden="true"><svg class="phb-ui-icon phb-ui-arrow" width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false"><path d="M6 3h15v15h-3V8.12L5.12 21 3 18.88 15.88 6H6z"/></svg></span></a>'

def org_team(area, title, members):
    people = ''
    for first, last in members:
        if area == "comm" and (first, last) == ("Erwan", "ROUXEL"):
            people += f'<li class="org-coach-entry" data-org-coach>{org_person_card(first, last, "erwan-comm", [("assets/club/cartes/erwan-team-comm.webp", "Erwan Rouxel, Team Comm", 512, 768)])}</li>'
        elif area == "arbitre" and first == "Christopher":
            people += f'<li class="org-coach-entry" data-org-coach>{org_person_card(first, last, "christopher-arbitre", [("assets/club/cartes/christopher-le-grand.webp", "Christopher Le Grand, arbitre du club", 512, 768)])}</li>'
        elif area == "arbitre" and first == "Joshua":
            people += f'<li class="org-coach-entry" data-org-coach>{org_person_card(first, last, "joshua-arbitre", [("assets/club/cartes/joshua-arbitre.webp", "Joshua Eloy, arbitre du club", 640, 960)])}</li>'
        elif area == "buvette" and first in {"Rozenn", "Franckie", "Jérôme"}:
            key = {"Rozenn": "rozenn-team-buvette", "Franckie": "franckie-team-buvette", "Jérôme": "jerome-team-buvette"}[first]
            people += f'<li class="org-coach-entry" data-org-coach>{org_person_card(first, last, key, [("assets/club/cartes/" + key + ".webp", first + " " + last + ", Team Buvette", 640, 960)])}</li>'
        else:
            people += f'<li><span>{escape(first)} <strong>{escape(last)}</strong></span></li>'
    return f'<article class="org-card org-{area}" data-reveal><h3>{escape(title)}</h3><ul>{people}</ul>{org_contact(area, title) if area in ORG_EMAILS else ""}</article>'


def org_coach_team(members):
    coach_cards = {
        ("Morgan", "PION"): ("morgan-coach", "assets/club/cartes/morgan-u15-garcons.webp", "Morgan Pion, coach U15 garçons"),
        ("Nathan", "RAOULT"): ("nathan", "assets/club/cartes/nathan-u18-garcons.webp", "Nathan Raoult, coach U18 garçons"),
        ("Joshua", "ELOY"): ("josh", "assets/club/cartes/josh-u11-mixte.webp", "Joshua Eloy, coach U11 mixte"),
        ("Yohann", "GUÉRIN"): ("yohann", "assets/photos/u11-mixte-coach-yohann-guerin-transparent.webp", "Carte de Yohann Guérin, coach des U11 mixtes"),
        ("Guillaume", "MICHEL"): ("guigui", "assets/seniors-masculins/coachs/guillaume-michel.webp", "Carte de Guillaume Michel, Guigui, coach des seniors masculins"),
        ("Jérôme", "QUEMENER"): ("jay", "assets/seniors-masculins/coachs/jerome-quemener.webp", "Carte de Jérôme Quemener, Jay, coach des seniors masculins"),
        ("Elsa", "DA SILVA"): ("elsa-coach", "assets/club/cartes/elsa-seniors-feminines.webp", "Elsa Da Silva, coach des seniors féminines"),
        ("Olivier", "BEAUX"): ("olivier", "assets/club/cartes/olivier-ecole-hand.webp", "Olivier Beaux, coach de l’école de hand"),
        ("Clara", "TOQUET"): ("clara", "assets/club/cartes/clara-baby-hand.webp", "Clara Toquet, encadrante Baby Hand"),
        ("David", "IMBAUD"): ("david", "assets/club/cartes/david-u13-filles.webp", "David Imbaud, coach U13 filles"),
        ("Erwan", "ROUXEL"): ("erwan-coach", "assets/club/cartes/erwan-u15-garcons.webp", "Erwan Rouxel, coach U15 garçons"),
        ("Katia", "JAVOUHEY"): ("katia-coach", "assets/club/cartes/katia-u15-filles.webp", "Katia Javouhey, coach U15 filles"),
    }
    people = []
    for first, last in members:
        card = coach_cards.get((first, last))
        if not card:
            people.append(f'<li><span>{escape(first)} <strong>{escape(last)}</strong></span></li>')
            continue
        key, image, alt = card
        cards = [(image, alt, 1024, 1536)]
        if key in {"elsa-coach", "olivier", "clara", "david", "erwan-coach"}:
            cards = [(image, alt, 512, 768)]
        if key == "david":
            cards.append(("assets/club/cartes/david-baby-hand.webp", "David Imbaud, encadrant Baby Hand", 640, 960))
        if key == "clara":
            cards.insert(0, ("assets/club/cartes/clara-u18-garcons.webp", "Clara Toquet, coach U18 garçons", 640, 960))
        people.append(f'<li class="org-coach-entry" data-org-coach>{org_person_card(first, last, key, cards)}</li>')
    return f'<article class="org-card org-coachs" data-reveal><h3>TEAM COACHS</h3><ul>{"".join(people)}</ul></article>'

office_members = [
    ("Présidente", "Elsa", "DA SILVA"),
    ("Vice-président", "Jérôme", "QUEMENER"),
    ("Trésorière", "Audrey", "GUILLOT"),
    ("Vice-trésorier", "Erwan", "ROUXEL"),
    ("Secrétaire", "Fanny", "CLEDY"),
    ("Vice-secrétaire", "Katia", "JAVOUHEY"),
]
office_people = ""
for role, first, last in office_members:
    card = {"Présidente": ("elsa-office", "elsa-presidente"), "Secrétaire": ("fanny", "fanny-secretaire"), "Trésorière": ("audrey", "audrey-tresoriere")}.get(role)
    if card:
        key, image = card
        office_people += f'<li class="org-coach-entry" data-org-coach><span class="org-role">{escape(role)}</span>{org_person_card(first, last, key, [("assets/club/cartes/" + image + ".webp", first + " " + last + ", " + role.lower(), 640, 960)])}</li>'
    else:
        office_people += f'<li><span class="org-role">{escape(role)}</span><span>{escape(first)} <strong>{escape(last)}</strong></span></li>'
org_chart=f'''<div class="org-chart" id="organigramme" aria-label="Organigramme du Ploufragan Handball">{org_team("sponsor", "TEAM SPONSOR", [("Jérôme","QUEMENER"),("Thomas","MIEUDONNET"),("Arnaud","DE LA HAUSSERAY"),("Guillaume","MICHEL"),("Maxime","PHILIPPE")])}<article class="org-card org-office" data-reveal><h3>BUREAU</h3><ul class="org-office-list">{office_people}</ul>{org_contact("office", "BUREAU")}</article>{org_team("comm", "TEAM COMM", [("Erwan","ROUXEL"),("Jean","BOIZARD"),("Josselin","MEAR")])}{org_team("buvette", "TEAM BUVETTE", [("Jérôme","LE JOLY"),("Rozenn","LE JOLY"),("Franckie","BLANCHET")])}{org_team("boutik", "TEAM « BOUTIK »", [("Jérôme","QUEMENER"),("Laetitia","HÉLIE")])}{org_coach_team([("Guillaume","MICHEL"),("David","IMBAUD"),("Olivier","BEAUX"),("Elsa","DA SILVA"),("Yohann","GUÉRIN"),("Jérôme","QUEMENER"),("Joshua","ELOY"),("Erwan","ROUXEL"),("Morgan","PION"),("Katia","JAVOUHEY"),("Nathan","RAOULT"),("Clara","TOQUET"),("Aurélien","GÉRARD")])}{org_team("arbitre", "TEAM ARBITRE", [("Christopher", "LE GRAND"), ("Joshua", "ELOY")])}</div>'''

staff_section='''<div id="club-david" class="staff-section" aria-labelledby="staff-title"><div class="staff-feature" data-reveal data-staff-animation><div class="staff-copy"><p class="staff-kicker"><span aria-hidden="true"></span>ÉDUCATEUR SPORTIF</p><h2 id="staff-title"><span>DAVID</span><strong>IMBAUD</strong></h2><p class="staff-description">Salarié du Ploufragan Handball.</p></div><figure class="staff-portrait staff-portrait-3d" aria-label="David Imbaud : handball, stages et encadrement"><div class="staff-rotor"><div class="staff-face"><img src="assets/club/david-encadrant.webp" alt="Portrait de David Imbaud en tenue du club" width="600" height="800" loading="lazy"></div><div class="staff-face"><img src="assets/club/david-stage.webp" alt="David Imbaud lors d’un stage du club" width="507" height="900" loading="lazy"></div></div></figure><button class="staff-motion-toggle" type="button" data-staff-motion aria-pressed="false" aria-label="Mettre en pause les photos" hidden><svg viewBox="0 0 24 24" aria-hidden="true"><rect x="6" y="4" width="4" height="16" rx="1"/><rect x="14" y="4" width="4" height="16" rx="1"/></svg></button></div></div>'''


# Keep the bureau and educator adjacent in both reading and visual order.
org_office = re.search(r'<article class="org-card org-office".*?</article>', org_chart, re.S).group(0)
org_chart = org_chart.replace(org_office, '')
org_chart = org_chart[:-6] + '<article class="org-card org-service-civique" data-reveal><h3>SERVICE CIVIQUE 2026–2027</h3><ul><li class="org-coach-entry" data-org-coach>' + org_person_card("Raphael", "Azevedo Mesquita", "raph-service-civique", [("assets/club/cartes/raph-service-civique.webp", "Raphael Azevedo Mesquita, service civique 2026–2027", 640, 960)]) + '</li></ul></article></div>'
org_chart = org_chart.replace('aria-label="Organigramme du Ploufragan Handball">', 'aria-label="Organigramme du Ploufragan Handball">' + org_office + staff_section, 1)

club_heading = f'''<header class="page-heading container club-page-heading" data-reveal><nav class="breadcrumb" aria-label="Fil d’Ariane"><a href="/">Accueil</a><span aria-hidden="true">/</span><span aria-current="page">Le club</span></nav><div class="club-heading-copy"><p class="eyebrow">PLOUFRAGAN HANDBALL <span>{SEASON_DISPLAY}</span></p><h1>LE <em>CLUB</em></h1><div class="club-heading-summary"><p>Le PHB accueille les enfants dès 3 ans, les équipes jeunes, les seniors et un groupe loisirs. Retrouvez ici les personnes qui font vivre le club et les salles où nous nous entraînons.</p><div class="actions">{button('Consulter les équipes','equipes.html')}{button('Découvrir notre histoire','articles/histoire-ploufragan-handball.html',True)}</div></div></div><div class="club-heading-emblem"><img src="assets/logo-phb-club-320.webp" srcset="assets/logo-phb-club-320.webp 320w, assets/logo-phb-club-600.webp 600w, assets/logo-phb-club-v2.webp 900w" sizes="(max-width:520px) 130px, (max-width:850px) 200px, 280px" alt="Logo du Ploufragan Handball" width="900" height="900"></div></header>'''
pages["club"]=page("club","Le club",club_heading+f'''<section class="container section after-heading"><div class="section-heading org-heading"><div><p class="eyebrow">ORGANISATION DU CLUB</p><h2 id="club-organigramme">ORGANIGRAMME <em>DU CLUB</em></h2></div></div>{org_chart}<div class="section-heading spaced"><h2 id="club-salles">LES <em>SALLES</em></h2></div>{locations}</section>''', extra_head='<link rel="stylesheet" href="assets/club.css?v=20261005-20"><script src="assets/club.js?v=20261005-2" defer></script>')
registration_cards = []
tariff_rows = []
for registration in CATEGORY_DATA["registration"]:
    label = registration["label"]
    category = CATEGORIES[registration["category"]]
    destinations = registration["links"]
    tariff_key = registration["tariffKey"]
    sessions = {len(CATEGORIES[key]["training"]) for key in registration["training"]}
    if len(sessions) != 1:
        raise ValueError(f"Nombre de séances incohérent pour {label}")
    session_count = sessions.pop()
    links = " · ".join(f'<a href="{slug}.html">{escape(link_label)} <span aria-hidden="true"><svg class="phb-ui-icon phb-ui-arrow" width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false"><path d="M6 3h15v15h-3V8.12L5.12 21 3 18.88 15.88 6H6z"/></svg></span></a>' for link_label, slug in destinations)
    if label == "Baby Hand":
        audience = f'Pour les enfants de <strong>{escape(category["age"])}</strong>, filles et garçons.'
    else:
        audience = f'Né(e) en <strong>{escape(category["birthYears"])}</strong>'
    registration_cards.append(f'''<article class="licence-category" data-reveal><div class="licence-category-top"><h3>{escape(label)}</h3><span>{session_count} séance{"s" if session_count > 1 else ""} / semaine</span></div><p>{audience}</p><div class="licence-category-links">{links}</div></article>''')
    tariff_rows.append(f'<tr><th scope="row">{escape(label)}</th><td>{LICENSES["tarifs"][tariff_key]} €</td></tr>')

gesthand_steps = [
    ("01", "RECEVOIR LE MESSAGE", "Après votre demande, suivez les instructions envoyées par le club pour accéder à Gest’Hand."),
    ("02", "OUVRIR GEST’HAND", "Ouvrez le lien reçu par courriel. Si le message manque, contactez le club avant de recommencer."),
    ("03", "COMPLÉTER LA DEMANDE", "Renseignez les informations demandées et ajoutez uniquement les pièces indiquées pour votre situation."),
]
gesthand_cards = "".join(f'''<li class="gesthand-step" data-reveal><span class="gesthand-number">{number}</span><div><h3>{title}</h3><p>{copy}</p></div></li>''' for number, title, copy in gesthand_steps)
faq_items = [
    ("Je n’ai pas reçu le mail Gest’Hand", "Vérifiez vos courriers indésirables, puis écrivez au club en indiquant le nom du licencié et la catégorie."),
    ("Je souhaite renouveler ma licence", f"Signalez votre renouvellement au club, puis suivez les instructions Gest’Hand transmises pour la saison {SEASON}."),
    ("Je change de club", "Contactez le PHB avant de lancer la demande : le club vous indiquera la démarche adaptée à votre situation."),
    ("Je souhaite faire un essai", "Écrivez au club en précisant l’année de naissance et la catégorie souhaitée. Il vous indiquera le créneau et les conditions d’accueil."),
    ("Je ne sais pas dans quelle catégorie inscrire mon enfant", "Consultez les années de naissance ci-dessus ou communiquez sa date de naissance au club pour être orienté."),
]
faq_html = "".join(f'<details class="licence-faq-item"><summary>{escape(question)}</summary><p>{escape(answer)}</p></details>' for question, answer in faq_items)
if HELLOASSO_URL:
    if not HELLOASSO_URL.startswith("https://"):
        raise ValueError("L’URL HelloAsso doit commencer par https://")
    payment_cta = button("FINALISER MON INSCRIPTION", HELLOASSO_URL, external=True)
else:
    payment_cta = button("Demander les modalités de paiement", 'mailto:tresoreriephb@gmail.com?subject=Paiement%20licence%20PHB')

trial_options = ['<option value="">Choisir une catégorie</option>']
trial_templates = []
for key in CATEGORY_DATA["landingOrder"]:
    if key == "jeunes":
        continue
    keys = CATEGORY_DATA["youthOrder"] if key == "jeunes" else [key]
    for category_id in keys:
        category = CATEGORIES[category_id]
        audience = category.get("age") or ("né(e) en " + category.get("birthYears", ""))
        trial_options.append(f'<option value="{category_id}">{escape(category["label"])} · {escape(audience)}</option>')
        sessions = ''.join(f'<li><strong>{escape(slot["day"])} {escape(slot["time"])}</strong><span>{escape(slot["venue"])}</span></li>' for slot in category["training"])
        trial_templates.append(f'<template data-trial-category="{category_id}"><h3>{escape(category["label"])}</h3><ul class="trial-sessions">{sessions}</ul><p>Contactez le club pour confirmer le créneau et les conditions de votre premier essai.</p><div class="actions">{button("Demander un essai", mail("Essai PHB — " + category["label"]))}{button("Voir l’équipe", category_id + ".html", True)}</div></template>')
# Include individual youth teams in the chooser alongside the adult categories.
for category_id in CATEGORY_DATA["youthOrder"]:
    category = CATEGORIES[category_id]
    trial_options.append(f'<option value="{category_id}">{escape(category["label"])} · né(e) en {escape(category["birthYears"])}</option>')
    sessions = ''.join(f'<li><strong>{escape(slot["day"])} {escape(slot["time"])}</strong><span>{escape(slot["venue"])}</span></li>' for slot in category["training"])
    trial_templates.append(f'<template data-trial-category="{category_id}"><h3>{escape(category["label"])}</h3><ul class="trial-sessions">{sessions}</ul><p>Contactez le club pour confirmer le créneau et les conditions de votre premier essai.</p><div class="actions">{button("Demander un essai", mail("Essai PHB — " + category["label"]))}{button("Voir l’équipe", category_id + ".html", True)}</div></template>')
trial_start = f'''<section class="trial-start" aria-labelledby="trial-start-title"><p class="eyebrow">VOTRE PREMIER ESSAI</p><h2 id="trial-start-title">TROUVEZ VOTRE <em>CRÉNEAU</em></h2><p>Choisissez la catégorie selon l’âge ou l’année de naissance, consultez les horaires, puis contactez le club.</p><label for="trial-category">Votre catégorie</label><select id="trial-category" data-trial-chooser disabled>{''.join(trial_options)}</select><div data-trial-result aria-live="polite"><p>Un doute sur la catégorie ? <a href="{mail('Essai PHB')}">Écrivez au club</a> en précisant l’année de naissance.</p></div>{''.join(trial_templates)}<noscript><p><a href="#categories">Consulter les catégories</a> · <a href="entrainements.html">Voir les horaires</a> · <a href="{mail('Essai PHB')}">Demander un essai</a></p></noscript></section>'''

registration_body = heading(
    "LICENCES <em>& INSCRIPTIONS</em>",
    "Licences & inscriptions",
    f"Saison {SEASON} · Trouvez votre catégorie, contactez le club, puis suivez les indications reçues pour compléter votre licence.",
) + f'''
<div class="container licence-page">
  {trial_start}
  <nav class="page-shortcuts" aria-label="Essai et renseignements"><a href="#essai">Faire un essai</a><a href="#contact-inscriptions">Contacter le club</a></nav>
  <nav class="content-filter licence-anchor-nav" aria-label="Accès rapide aux rubriques d’inscription" data-registration-nav>
    <span class="content-filter-label" id="registration-nav-title">Aller à</span>
    <div class="content-filter-choice">
      <button class="content-filter-trigger" type="button" data-filter-trigger aria-expanded="false" aria-haspopup="listbox" aria-controls="registration-nav-options" aria-labelledby="registration-nav-title registration-nav-selected"><span id="registration-nav-selected" data-filter-selected>Catégories</span><span class="content-filter-chevron" aria-hidden="true">⌄</span></button>
      <div class="content-filter-menu" id="registration-nav-options" data-filter-menu role="listbox" aria-label="Rubriques d’inscription" hidden>
        <button type="button" role="option" data-registration-target="categories" aria-selected="true">Catégories</button><button type="button" role="option" data-registration-target="essai" aria-selected="false">Essai</button><button type="button" role="option" data-registration-target="demarches" aria-selected="false">Démarches</button><button type="button" role="option" data-registration-target="gesthand" aria-selected="false">Gest’Hand</button><button type="button" role="option" data-registration-target="documents" aria-selected="false">Documents</button><button type="button" role="option" data-registration-target="tarifs" aria-selected="false">Tarifs</button><button type="button" role="option" data-registration-target="aides" aria-selected="false">Aides</button><button type="button" role="option" data-registration-target="paiement" aria-selected="false">Paiement</button><button type="button" role="option" data-registration-target="faq" aria-selected="false">FAQ</button><button type="button" role="option" data-registration-target="contact-inscriptions" aria-selected="false">Contact</button>
      </div>
    </div>
  </nav>
  <details class="licence-fold licence-section" id="categories" name="licence-rubriques" data-registration-section>
    <summary><span class="licence-fold-index">01</span><strong>CATÉGORIES</strong><small>Âges, équipes et entraînements</small></summary>
    <div class="licence-fold-body">
    <div class="section-heading" data-reveal><div><p class="eyebrow">SAISON {SEASON_DISPLAY}</p><h2 id="licence-categories-title">TROUVER MA <em>CATÉGORIE</em></h2></div></div>
    <div class="licence-category-grid">{"".join(registration_cards)}</div>
    <p class="licence-footnote">Une question sur l’âge ou les horaires ? Contactez le club avant de commencer votre demande.</p>
    </div>
  </details>
  <details class="licence-fold licence-section" id="essai" name="licence-rubriques" data-registration-section>
    <summary><span class="licence-fold-index">02</span><strong>ESSAI</strong><small>Découvrir le club avant de s’inscrire</small></summary>
    <div class="licence-fold-body licence-try" data-reveal>
    <div><p class="eyebrow">DÉCOUVRIR LE CLUB</p><h2 id="licence-try-title">ENVIE D’ESSAYER <em>AVANT DE VOUS INSCRIRE ?</em></h2><p>Indiquez l’année de naissance et la catégorie souhaitée. Le club vous confirmera le créneau et les conditions de l’essai.</p></div>
    {button("Demander un essai", mail(f"Essai handball PHB {SEASON_SLUG}"))}
    </div>
  </details>
  <details class="licence-fold licence-section" id="demarches" name="licence-rubriques" data-registration-section>
    <summary><span class="licence-fold-index">03</span><strong>DÉMARCHES</strong><small>Nouvelle licence ou renouvellement</small></summary>
    <div class="licence-fold-body">
    <div class="section-heading" data-reveal><div><p class="eyebrow">VOTRE SITUATION</p><h2 id="licence-demarches-title">NOUVELLE LICENCE <em>OU RENOUVELLEMENT</em></h2></div></div>
    <div class="licence-route-grid">
      <article class="information-panel licence-route" data-reveal><span class="licence-route-number" aria-hidden="true">01</span><h3>NOUVELLE LICENCE</h3><p>Écrivez au club avec le nom, l’année de naissance et la catégorie souhaitée. Le club vous transmettra les indications pour commencer votre demande.</p><a class="text-link" href="{escape(mail(f"Nouvelle licence PHB {SEASON_SLUG}"), quote=True)}">Contacter le club <svg class="phb-ui-icon phb-ui-arrow" width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false"><path d="M6 3h15v15h-3V8.12L5.12 21 3 18.88 15.88 6H6z"/></svg></a></article>
      <article class="information-panel licence-route" data-reveal><span class="licence-route-number" aria-hidden="true">02</span><h3>RENOUVELLEMENT</h3><p>Signalez que vous renouvelez votre licence. Suivez ensuite le courriel Gest’Hand et les modalités communiquées par le club pour cette saison.</p><a class="text-link" href="{escape(mail(f"Renouvellement PHB {SEASON_SLUG}"), quote=True)}">Demander les indications <svg class="phb-ui-icon phb-ui-arrow" width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false"><path d="M6 3h15v15h-3V8.12L5.12 21 3 18.88 15.88 6H6z"/></svg></a></article>
    </div>
    </div>
  </details>
  <details class="licence-fold licence-section" id="gesthand" name="licence-rubriques" data-registration-section>
    <summary><span class="licence-fold-index">04</span><strong>GEST’HAND</strong><small>Compléter la demande de licence</small></summary>
    <div class="licence-fold-body">
    <div class="section-heading" data-reveal><div><p class="eyebrow">PARCOURS DE LICENCE</p><h2 id="licence-gesthand-title">TUTORIEL <em>GEST’HAND</em></h2></div></div>
    <ol class="gesthand-grid">{gesthand_cards}</ol>
    <div class="licence-service-links" data-reveal><p>Pour compléter une licence, utilisez le lien personnel envoyé par courriel après la demande au club. L’accès général Gest’Hand est réservé aux comptes habilités.</p><a class="text-link" href="{GESTHAND_URL}" target="_blank" rel="noopener noreferrer">Accéder à Gest’Hand <svg class="phb-ui-icon phb-ui-arrow" width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false"><path d="M6 3h15v15h-3V8.12L5.12 21 3 18.88 15.88 6H6z"/></svg></a></div>
    </div>
  </details>
  <div class="licence-paired">
    <details class="licence-fold licence-section licence-documents" id="documents" name="licence-rubriques" data-registration-section>
      <summary><span class="licence-fold-index">05</span><strong>DOCUMENTS</strong><small>Pièces à prévoir</small></summary>
      <div class="licence-fold-body">
      <div class="section-heading" data-reveal><div><p class="eyebrow">DOSSIER</p><h2 id="licence-documents-title">DOCUMENTS <em>À PRÉVOIR</em></h2></div></div>
      <div class="information-panel" data-reveal><h3>POUR LES MINEURS</h3><p>Le jeune et son représentant légal remplissent le questionnaire de santé prévu par la FFHandball. Une attestation est demandée. Si une réponse conduit à un examen médical, un certificat de moins de six mois est nécessaire.</p><h3>POUR LES MAJEURS</h3><p>En compétition comme en loisir, la création d’une licence nécessite un certificat médical. Pour un renouvellement, il est demandé au minimum toutes les trois saisons. Entre ces renouvellements, le licencié atteste avoir répondu négativement à toutes les rubriques du questionnaire de santé ; sinon, un nouveau certificat est nécessaire.</p><h3>ENCADREMENT & OFFICIELS</h3><p>Certains licenciés sont soumis aux obligations d’honorabilité prévues par la FFHandball. Le club vous précisera les démarches correspondant à votre situation.</p><a class="text-link" href="https://www.ffhandball.fr/wp-content/uploads/2026/06/05_Reglement-medical_2026-27.pdf" target="_blank" rel="noopener noreferrer">Règlement médical FFHandball {SEASON} <svg class="phb-ui-icon phb-ui-arrow" width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false"><path d="M6 3h15v15h-3V8.12L5.12 21 3 18.88 15.88 6H6z"/></svg></a><p class="licence-pending-label">Suivez les indications du club et de Gest’Hand pour les pièces correspondant à votre demande.</p></div>
      </div>
    </details>
    <details class="licence-fold licence-section licence-tariffs" id="tarifs" name="licence-rubriques" data-registration-section>
      <summary><span class="licence-fold-index">06</span><strong>TARIFS</strong><small>Prix des licences par catégorie</small></summary>
      <div class="licence-fold-body">
      <div class="section-heading" data-reveal><div><p class="eyebrow">SAISON {SEASON_DISPLAY}</p><h2 id="licence-tarifs-title">TARIFS <em>LICENCES</em></h2></div></div>
      <div class="paper-panel" data-reveal><table class="licence-tariff-table"><caption class="sr-only">Tarifs des licences {SEASON} par catégorie</caption><thead><tr><th>Catégorie</th><th>Tarif</th></tr></thead><tbody>{"".join(tariff_rows)}</tbody></table></div>
      </div>
    </details>
  </div>
  <details class="licence-fold licence-section" id="aides" name="licence-rubriques" data-registration-section>
    <summary><span class="licence-fold-index">07</span><strong>AIDES & RÉDUCTIONS</strong><small>Familles, bénévoles et dispositifs</small></summary>
    <div class="licence-fold-body">
    <div class="section-heading" data-reveal><div><p class="eyebrow">SITUATIONS PARTICULIÈRES</p><h2 id="licence-aides-title">AIDES <em>& RÉDUCTIONS</em></h2></div></div>
    <div class="licence-aids-grid">
      <article class="information-panel" data-reveal><h3>PLUSIEURS LICENCES</h3><p>Une réduction est applicable dès deux licences dans la même famille. Écrivez aux trésorières pour connaître le montant et la marche à suivre.</p><a class="text-link" href="mailto:tresoreriephb@gmail.com">tresoreriephb@gmail.com <svg class="phb-ui-icon phb-ui-arrow" width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false"><path d="M6 3h15v15h-3V8.12L5.12 21 3 18.88 15.88 6H6z"/></svg></a></article>
      <article class="information-panel" data-reveal><h3>BÉNÉVOLES</h3><p>La licence est offerte aux bénévoles non pratiquants. Pour les bénévoles pratiquants, elle est proposée à prix coûtant avec un chèque de caution égal au prix total.</p></article>
      <article class="information-panel" data-reveal><h3>AUTRES AIDES</h3><p>Bon CAF et ANCV : contactez les trésorières pour les modalités. Pass’Sport et autres dispositifs : éligibilité et acceptation à confirmer auprès du club.</p></article>
    </div>
    </div>
  </details>
  <details class="licence-fold licence-section" id="paiement" name="licence-rubriques" data-registration-section>
    <summary><span class="licence-fold-index">08</span><strong>PAIEMENT</strong><small>Finaliser l’inscription</small></summary>
    <div class="licence-fold-body licence-payment" data-reveal>
    <div><p class="eyebrow">PAIEMENT DE LA LICENCE</p><h2 id="licence-payment-title">FINALISER <em>MON INSCRIPTION</em></h2><p>Le lien de paiement par carte bancaire est communiqué sur TeamPulse. Les licences avec réduction (bon CAF, ANCV, bénévole pratiquant…) ne peuvent pas utiliser ce paiement CB : contactez les trésorières pour les modalités adaptées.</p><p class="licence-pack-note">Un pack rentrée maillot + short sera proposé pour démarrer la saison.</p></div>
    <div class="licence-payment-action">{payment_cta}<small>{"Ouvrir le paiement sécurisé HelloAsso." if HELLOASSO_URL else "Le lien de paiement sera communiqué sur TeamPulse."}</small><a class="text-link" href="{escape(TEAMPULSE_PLAY_URL, quote=True)}" target="_blank" rel="noopener noreferrer">Installer TeamPulse sur Google Play <svg class="phb-ui-icon phb-ui-arrow" width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false"><path d="M6 3h15v15h-3V8.12L5.12 21 3 18.88 15.88 6H6z"/></svg></a><a class="text-link" href="{escape(TEAMPULSE_APP_STORE_URL, quote=True)}" target="_blank" rel="noopener noreferrer">Installer TeamPulse sur l’App Store <svg class="phb-ui-icon phb-ui-arrow" width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false"><path d="M6 3h15v15h-3V8.12L5.12 21 3 18.88 15.88 6H6z"/></svg></a></div>
    </div>
  </details>
  <details class="licence-fold licence-section licence-faq" id="faq" name="licence-rubriques" data-registration-section>
    <summary><span class="licence-fold-index">09</span><strong>QUESTIONS FRÉQUENTES</strong><small>Les réponses aux demandes courantes</small></summary>
    <div class="licence-fold-body">
    <div class="section-heading" data-reveal><div><p class="eyebrow">BESOIN D’AIDE ?</p><h2 id="licence-faq-title">QUESTIONS <em>FRÉQUENTES</em></h2></div></div>
    <div class="licence-faq-list">{faq_html}</div>
    </div>
  </details>
  <details class="licence-fold licence-section" id="contact-inscriptions" name="licence-rubriques" data-registration-section>
    <summary><span class="licence-fold-index">10</span><strong>CONTACT</strong><small>Une question sur votre licence</small></summary>
    <div class="licence-fold-body licence-contact" data-reveal>
    <div><p class="eyebrow">LE CLUB VOUS RÉPOND</p><h2 id="licence-contact-title">UNE QUESTION <em>SUR VOTRE LICENCE ?</em></h2><p>Précisez la catégorie et l’année de naissance de la personne concernée.</p></div>
    <div class="licence-contact-links"><a href="mailto:ploufraganhandball@gmail.com">ploufraganhandball@gmail.com</a><a href="tel:+33636618800">06 36 61 88 00</a></div>
    </div>
  </details>
</div>'''
pages["inscriptions"] = page(
    "inscriptions",
    f"Licences & inscriptions {SEASON}",
    registration_body,
    description=f"Licences et inscriptions {SEASON} du Ploufragan Handball : catégories, années de naissance, tarifs, démarches Gest’Hand, paiement et contact.",
)
pages["inscriptions"] = pages["inscriptions"].replace('</head>', '<link rel="stylesheet" href="assets/trial-start.css?v=20261011-1"><script src="assets/trial-start.js?v=20261011-1" defer></script></head>')


competition_cards=''.join(f'''<article class="competition-card" data-results-item data-team="{escape(results_team_key(t['label'], t.get('teamName', '')), quote=True)}" data-reveal><p class="eyebrow">{escape(t['pool'])}</p><h3>{escape(clean_label(results_team_key(t['label'], t.get('teamName', ''))))}</h3><div><a href="{escape(t['url'],quote=True)}" target="_blank" rel="noopener noreferrer">Calendrier FFHandball <svg class="phb-ui-icon phb-ui-arrow" width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false"><path d="M6 3h15v15h-3V8.12L5.12 21 3 18.88 15.88 6H6z"/></svg></a><a href="{escape(t['ranking'],quote=True)}" target="_blank" rel="noopener noreferrer">Classement <svg class="phb-ui-icon phb-ui-arrow" width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false"><path d="M6 3h15v15h-3V8.12L5.12 21 3 18.88 15.88 6H6z"/></svg></a></div></article>''' for t in RESULTS["teams"])
sync_months = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre")
if RESULTS.get("updatedAt"):
    sync_time = datetime.fromisoformat(RESULTS["updatedAt"]).astimezone(ZoneInfo("Europe/Paris"))
    sync_label = f'Données FFHandball actualisées le {sync_time.day} {sync_months[sync_time.month - 1]} à {sync_time:%Hh%M}'.replace("h00", "h")
    sync_source = f'<span class="data-source">Source : FFHandball<br><time datetime="{escape(RESULTS["updatedAt"], quote=True)}">{escape(sync_label)}</time></span>'
else:
    sync_source = '<span class="data-source">Source : FFHandball<br>Dernière synchronisation non disponible</span>'
result_filter_buttons = ''.join(f'<button type="button" role="option" data-results-team="{escape(label, quote=True)}" aria-selected="false">{escape(clean_label(label))}</button>' for label in dict.fromkeys(results_team_key(team['label'], team.get('teamName', '')) for team in RESULTS["teams"]))
results_filter = f'''<div class="content-filter" data-results-filter data-reveal><span class="content-filter-label" id="results-filter-title">Équipe</span><div class="content-filter-choice"><button class="content-filter-trigger" type="button" data-filter-trigger aria-expanded="false" aria-haspopup="listbox" aria-controls="results-filter-options" aria-labelledby="results-filter-title results-filter-selected"><span id="results-filter-selected" data-filter-selected>Toutes les équipes</span><span class="content-filter-chevron" aria-hidden="true">⌄</span></button><div class="content-filter-menu" id="results-filter-options" data-filter-menu role="listbox" aria-label="Équipes" hidden><button type="button" role="option" data-results-team="" aria-selected="true">Toutes les équipes</button>{result_filter_buttons}</div></div><span class="content-filter-count" data-results-status aria-live="polite">Toutes les équipes affichées</span></div>'''
results_heading_media = heading_video(
    "assets/blog/blog-logo-orbit.mp4",
    "assets/blog/blog-logo-first.webp",
    "data-results-logo-video",
    "results-intro-media",
)
scores_eyebrow = "WEEK-END EN COURS" if weekend_switch_active else "DERNIER WEEK-END"
results_controls = '<div class="content-sections" data-results-sections hidden aria-label="Choisir les informations sportives"><button type="button" data-results-section="scores" aria-pressed="true">Résultats</button><button type="button" data-results-section="upcoming" aria-pressed="false">Prochains matchs</button><button type="button" data-results-section="competitions" aria-pressed="false">Championnats</button><button type="button" data-results-section="all" aria-pressed="false">Tout afficher</button></div>'
undated_upcoming = ''.join(match_card(t['undatedMatches'][0]) for t in RESULTS['teams'] if t.get('undatedMatches') and not any(t['internalId'] in (m.get('homeTeamId'), m.get('awayTeamId')) and m['date'][:10] < t['undatedMatches'][0]['calendarStart'] for m in upcoming))
results_panels = f'''<div class="results-panel" id="resultats" data-results-panel="scores"><div class="section-heading"><div><p class="eyebrow">{scores_eyebrow}</p><h2>LES <em>SCORES</em></h2></div>{sync_source}</div><div class="matches-grid" data-results-scores>{''.join(match_card(m, pending_score=not m["played"]) for m in score_matches) or '<p class="season-empty">Aucun match annoncé pour cette semaine.</p>'}</div></div><div class="results-panel" id="prochains-matchs" data-results-panel="upcoming"><div class="section-heading"><h2>PROCHAINS <em>MATCHS</em></h2></div><div class="matches-grid" data-results-upcoming>{undated_upcoming + ''.join(match_card(m) for m in next_round_matches(upcoming)) or '<p class="season-empty">Aucun prochain match annoncé.</p>'}</div></div><div class="results-panel" id="classements" data-results-panel="competitions"><div class="section-heading"><div><p class="eyebrow">{len(RESULTS["teams"])} ÉQUIPES ENGAGÉES</p><h2>SUIVRE LES <em>CHAMPIONNATS</em></h2></div></div><div class="competitions-grid">{competition_cards}</div></div>'''
pages["resultats"]=page("resultats","Résultats et championnats",heading("RÉSULTATS<br><em>& CHAMPIONNATS</em>","Résultats","Choisissez votre équipe pour retrouver ses résultats, ses prochains matchs et son championnat.",css_class="animated-heading results-heading",extra=results_heading_media)+f'<section class="container section after-heading">{results_filter}{results_controls}{results_panels}</section>')


product_cards=''.join(product_card(product) for product in PRODUCTS)
shop_filter = '''<div class="content-filter shop-filter" data-shop-filter data-reveal><span class="content-filter-label" id="shop-filter-title">Collection</span><div class="content-filter-choice"><button class="content-filter-trigger" type="button" data-filter-trigger aria-expanded="false" aria-haspopup="listbox" aria-controls="shop-filter-options" aria-labelledby="shop-filter-title shop-filter-selected"><span id="shop-filter-selected" data-filter-selected>Tous les articles</span><span class="content-filter-chevron" aria-hidden="true">⌄</span></button><div class="content-filter-menu" id="shop-filter-options" data-filter-menu role="listbox" aria-label="Catégories de la boutique" hidden><button type="button" role="option" data-shop-filter-value="" aria-selected="true">Tous les articles</button><button type="button" role="option" data-shop-filter-value="homme" aria-selected="false">Homme</button><button type="button" role="option" data-shop-filter-value="femme" aria-selected="false">Femme</button><button type="button" role="option" data-shop-filter-value="enfant" aria-selected="false">Enfant</button><button type="button" role="option" data-shop-filter-value="accessoires" aria-selected="false">Accessoires</button></div></div><span class="content-filter-count" data-shop-status aria-live="polite">Tous les articles affichés</span></div>'''
shop_heading_media = heading_video(
    "assets/videos/boutique-animation.mp4",
    "assets/videos/boutique-animation-first.webp",
    "data-shop-logo-video",
    "boutique-intro-media",
)
pages["boutique"]=page("boutique","Boutique",heading("LA <em>BOUTIQUE</em>","Boutique","Les commandes et paiements sont réalisés sur la boutique Equip Club.",css_class="animated-heading boutique-heading",extra=shop_heading_media)+f'''<section class="container section after-heading"><div class="shop-intro" data-reveal><div><h2><span data-shop-count>{len(PRODUCTS)}</span> ARTICLES</h2><p>Prix vérifiés le {shop_price_date}. Tailles, stocks et personnalisation sur Equip Club.</p><p class="shop-delivery-note">Si vous choisissez la livraison « en boutique » sur Equip Club, votre commande arrive au club.</p></div><a class="text-link" href="{SHOP}" target="_blank" rel="noopener noreferrer">Boutique officielle <svg class="phb-ui-icon phb-ui-arrow" width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false"><path d="M6 3h15v15h-3V8.12L5.12 21 3 18.88 15.88 6H6z"/></svg></a></div>{shop_filter}<div class="products-grid">{product_cards}</div></section>''')

def partner_card(name, address):
    image = partner_image(name, f"Logo {name}")
    destination = PARTNER_DATA['websites'][name]
    site_attrs = f'href="{escape(destination, quote=True)}" target="_blank" rel="noopener noreferrer sponsored"'
    logo = f'<a class="partner-logo" {site_attrs} aria-label="Visiter le site de {escape(name, quote=True)}">{image}</a>' if image else ''
    missing = ' partner-card-no-logo' if not image else ''
    label = 'Facebook' if 'facebook.com/' in destination else 'Site officiel'
    maps_query = quote(f"{name}, {address.replace(' · ', ', ')}")
    maps_url = f"https://www.google.com/maps/search/?api=1&query={maps_query}"
    return f'''<article class="partner-card{missing}" data-reveal>{logo}<div><a class="partner-name" {site_attrs}><h2>{escape(name)}</h2></a><a class="partner-map" href="{escape(maps_url, quote=True)}" target="_blank" rel="noopener noreferrer" aria-label="Voir l’adresse de {escape(name, quote=True)} sur Google Maps">{escape(address)} <span aria-hidden="true"><svg class="phb-ui-icon phb-ui-arrow" width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false"><path d="M6 3h15v15h-3V8.12L5.12 21 3 18.88 15.88 6H6z"/></svg></span></a><a class="partner-site" {site_attrs}>{label}</a></div><a class="partner-arrow" {site_attrs} aria-label="Visiter le site de {escape(name, quote=True)}"><svg class="phb-ui-icon phb-ui-arrow" width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false"><path d="M6 3h15v15h-3V8.12L5.12 21 3 18.88 15.88 6H6z"/></svg></a></article>'''


partner_cards=''.join(partner_card(name, address) for name,address,handle in PARTNERS)
pages["partenaires"]=page("partenaires","Partenaires",heading("LES <em>PARTENAIRES</em>","Partenaires",f"{len(PARTNERS)} partenaires du Ploufragan Handball.")+f'''<section class="container section after-heading"><a class="information-panel participation participation-link" href="devenir-partenaire.html" data-reveal><span class="eyebrow">ENTREPRISES & ACTEURS LOCAUX</span><h2>DEVENEZ PARTENAIRE DU PHB</h2><p>Découvrez le club, les supports de visibilité et la commission partenariats.</p><span class="button">Découvrir le partenariat <span aria-hidden="true"><svg class="phb-ui-icon phb-ui-arrow" width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false"><path d="M6 3h15v15h-3V8.12L5.12 21 3 18.88 15.88 6H6z"/></svg></span></span></a><div class="partners-grid">{partner_cards}</div></section>''', show_partner_marquee=False)

def sponsor_metric(item):
    return f'<div class="sponsor-stat"><strong>{escape(str(item["valeur"]))}</strong><span>{escape(item["label"])}</span><small>{escape(item["source"])}</small></div>'

sponsor_contact_url = "mailto:jay.quemener@gmail.com?subject=Devenir%20partenaire%20du%20PHB"
sponsor_logos = ''.join(
    f'<a href="{escape(PARTNER_DATA["websites"][name], quote=True)}" target="_blank" rel="noopener noreferrer sponsored" aria-label="{escape(name, quote=True)}">{partner_image(name, "") or f"<span>{escape(name)}</span>"}<small>{escape(name)}</small></a>'
    for name, _, _ in PARTNERS
)
sponsor_names = ''.join(f'<li>{escape(first)} <strong>{escape(last)}</strong></li>' for first, last in SPONSOR_TEAM)
partner_body = f'''
<header class="container sponsor-hero sponsor-v2">
  <nav class="breadcrumb" aria-label="Fil d’Ariane"><a href="/">Accueil</a><span aria-hidden="true">/</span><a href="partenaires.html">Partenaires</a><span aria-hidden="true">/</span><span aria-current="page">Devenir partenaire</span></nav>
  <div class="sponsor-hero-layout">
    <div class="sponsor-hero-copy"><p class="eyebrow">ENTREPRISES LOCALES · {SEASON_DISPLAY}</p><h1>VOTRE ENTREPRISE.<br><em>NOTRE COLLECTIF.</em></h1><p>Devenez partenaire du Ploufragan Handball. Faites vivre le sport près de chez vous et donnez à votre entreprise une place sur le terrain, dans la salle et dans la vie du club.</p><div class="sponsor-hero-actions">{button("PARLONS DE VOTRE PROJET", sponsor_contact_url)}<a class="text-link" href="#sponsor-maillots">Découvrir les possibilités ↓</a></div><p class="sponsor-hero-duration">La plupart de nos partenariats : <strong>2 ans, 2 saisons à nos côtés.</strong></p></div>
    <figure class="sponsor-hero-photo"><img src="assets/photos/seniors-masculins-1-equipe-2026.webp" alt="Les Seniors masculins du PHB portent les couleurs du club et de leurs sponsors maillots" width="960" height="564" fetchpriority="high"><figcaption>Une entreprise locale. Une équipe qui porte vos couleurs.</figcaption></figure>
  </div>
  <div class="sponsor-proof">{''.join(sponsor_metric(item) for item in SPONSOR_DATA["chiffres"] if item.get("valeur") is not None)}<p>Votre soutien aide à équiper les équipes, former les jeunes et les bénévoles, et rendre le handball accessible à tous.</p></div>
</header>
<div class="container sponsor-page sponsor-v2">
  <section class="sponsor-maillot-row" aria-labelledby="sponsor-maillots">
    <article class="sponsor-maillot"><div class="sponsor-maillot-copy"><p class="eyebrow">SPONSORS MAILLOTS</p><h2 id="sponsor-maillots">VOTRE LOGO.<br><em>LEUR MAILLOT.</em></h2><p>Sur une tenue de match ou d’échauffement, votre marque accompagne une équipe tout au long de la saison : matchs, photos et temps forts du collectif.</p><p>Jeunes, seniors féminines ou masculins : choisissons ensemble l’équipe, le support et l’emplacement adaptés à votre entreprise.</p><a class="text-link" href="{sponsor_contact_url}">Échanger sur les maillots <svg class="phb-ui-icon phb-ui-arrow" width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false"><path d="M6 3h15v15h-3V8.12L5.12 21 3 18.88 15.88 6H6z"/></svg></a></div><figure><img src="assets/photos/u18-garcons-equipe-2026.webp" alt="Les U18 garçons du PHB avec le logo de leur sponsor sur leurs maillots" width="679" height="517" loading="lazy"><figcaption>Les partenaires font partie du collectif.</figcaption></figure></article>
    <aside class="sponsor-duration" aria-labelledby="sponsor-duration-title"><div class="sponsor-duration-number" aria-hidden="true">2<span>ans</span></div><p class="eyebrow">UN SOUTIEN QUI DURE</p><h2 id="sponsor-duration-title">LA PLUPART DE NOS PARTENARIATS <em>SUR DEUX ANS</em></h2><p>Vous accompagnez le PHB sur deux saisons. Ce rythme permet aussi de soutenir une autre association l’année suivante, en N+1, tout en restant partenaire du club.</p><small>Durée et modalités définies ensemble selon le support choisi.</small></aside>
  </section>
  <section class="sponsor-options" aria-labelledby="sponsor-options-title"><div class="section-heading"><div><p class="eyebrow">À CHACUN SA PLACE DANS LE CLUB</p><h2 id="sponsor-options-title">BIEN PLUS <em>QU’UN LOGO</em></h2></div><p>Quelques possibilités pour imaginer votre partenariat. La Team Sponsor vous présente ensuite une offre adaptée.</p></div>
    <div class="sponsor-offer-grid">
      <article class="sponsor-formula"><img src="assets/partenariat/salle-hoedic.png" alt="La salle Hœdic, lieu des matchs et de la visibilité des partenaires" width="297" height="234" loading="lazy"><div><span class="sponsor-offer-number">01 / DANS LA SALLE</span><h3>UN PANNEAU <em>À VOTRE IMAGE</em></h3><p>Votre entreprise visible à Hœdic auprès des joueurs, des familles, des supporters et des autres utilisateurs de la salle. Panneau ou visibilité autour du terrain : discutons des possibilités.</p></div></article>
      <article class="sponsor-formula"><img src="assets/partenariat/ballon-match.png" alt="Un ballon de handball, au cœur du soutien aux équipes" width="338" height="234" loading="lazy"><div><span class="sponsor-offer-number">02 / BALLONS DE MATCH</span><h3>OFFREZ DES <em>BALLONS DE MATCH</em></h3><p>Votre soutien finance deux ballons de match pour les équipes jeunes et seniors. Vous êtes invité au coup d’envoi et devenez le partenaire privilégié du week-end de matchs.</p></div></article>
      <article class="sponsor-formula sponsor-more"><div class="sponsor-comm-visual" aria-hidden="true"><span>VOTRE PROJET.<br><b>PARLONS-EN.</b></span></div><div><span class="sponsor-offer-number">03 / D’AUTRES POSSIBILITÉS</span><h3>D’AUTRES OFFRES <em>SONT DISPONIBLES</em></h3><p>Ces exemples ne présentent qu’une partie des possibilités. Contactez la Team Sponsor pour découvrir les autres offres et construire un partenariat adapté à votre entreprise.</p>{button("CONTACTER LA TEAM SPONSOR", sponsor_contact_url)}</div></article>
      <article class="sponsor-formula sponsor-communication"><div class="sponsor-comm-visual" aria-hidden="true"><img src="assets/logo-phb-embleme.webp" alt="" width="256" height="256"><span>ON JOUE<br><b>COLLECTIF.</b></span></div><div><span class="sponsor-offer-number">04 / LA COMM DU CLUB</span><h3>DE LA VISIBILITÉ. <em>DES RENCONTRES.</em></h3><p>Un encart sur le site du club, une présence dans les publications Facebook des matchs et résultats, et des invitations à la soirée sponsors et aux soirées gala.</p><small>Ces accompagnements sont offerts dans le cadre du partenariat convenu.</small></div></article>
    </div>
  </section>
  <div class="sponsor-bottom-grid">
    <section class="sponsor-mecenat" aria-labelledby="sponsor-mecenat-title"><p class="eyebrow">UNE AUTRE FAÇON DE NOUS SOUTENIR</p><h2 id="sponsor-mecenat-title">CHOISIR <em>LE MÉCÉNAT</em></h2><p>Vous souhaitez soutenir le projet associatif ? Vous choisissez le montant de votre don, sans minimum imposé par le club.</p><div class="sponsor-tax"><strong>60 %</strong><p>Les dons éligibles au mécénat d’entreprise peuvent ouvrir droit à une réduction d’impôt de 60 %, dans le cas général et dans les limites légales.</p></div><ol class="sponsor-steps"><li><strong>Votre don</strong><span>Un montant choisi selon vos possibilités.</span></li><li><strong>Le cadre</strong><span>Une convention et un reçu fiscal pour les dons éligibles.</span></li><li><strong>La déclaration</strong><span>Vous déclarez le don avec les justificatifs nécessaires.</span></li></ol><p class="sponsor-tax-note">Le mécénat et le sponsoring avec contrepartie publicitaire relèvent de cadres distincts. La Team Sponsor vous aide à préciser votre démarche.</p><a class="text-link" href="https://www.impots.gouv.fr/professionnel/dons-et-reduction-dimpot" target="_blank" rel="noopener noreferrer">Conditions du mécénat · impots.gouv.fr <svg class="phb-ui-icon phb-ui-arrow" width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false"><path d="M6 3h15v15h-3V8.12L5.12 21 3 18.88 15.88 6H6z"/></svg></a></section>
    <section class="sponsor-team-contact" aria-labelledby="sponsor-contact-title"><p class="eyebrow">CONSTRUISONS VOTRE PARTENARIAT</p><h2 id="sponsor-contact-title">UN PREMIER ÉCHANGE.<br><em>LA TEAM SPONSOR.</em></h2><p>Maillots, salle, match ou mécénat : dites-nous ce qui vous intéresse. Nous vous présentons les supports disponibles et construisons une proposition selon vos objectifs et votre budget.</p>{button("CONTACTER LA TEAM SPONSOR", sponsor_contact_url)}<div class="sponsor-contact-links"><a href="mailto:jay.quemener@gmail.com">jay.quemener@gmail.com</a><a href="tel:+33663388128">Jérôme · 06 63 38 81 28</a></div><div class="sponsor-team-names"><p class="eyebrow">VOS INTERLOCUTEURS</p><ul>{sponsor_names}</ul></div></section>
  </div>
  <section class="sponsor-current" aria-labelledby="sponsor-current"><div class="section-heading"><div><p class="eyebrow">ILS FONT DÉJÀ PARTIE DU COLLECTIF</p><h2 id="sponsor-current">MERCI À <em>NOS PARTENAIRES</em></h2></div><a class="text-link" href="partenaires.html">Voir tous les partenaires <svg class="phb-ui-icon phb-ui-arrow" width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false"><path d="M6 3h15v15h-3V8.12L5.12 21 3 18.88 15.88 6H6z"/></svg></a></div><div class="sponsor-logo-grid">{sponsor_logos}</div></section>
</div>'''
pages["devenir-partenaire"] = page("devenir-partenaire", "Devenir partenaire du PHB", partner_body, active="partenaires", description="Sponsors maillots, panneaux, ballon du match et mécénat : découvrez comment accompagner le Ploufragan Handball et contactez la Team Sponsor.")

def blog_heading():
    media = heading_video(
        "assets/blog/blog-ploufy-reading.mp4",
        "assets/blog/blog-ploufy-reading-first.webp",
        "data-blog-logo-video",
        "blog-intro-media",
    )
    return heading("LE <em>BLOG DU PHB</em>", "Blog", "Portraits, histoires et coulisses du Ploufragan Handball.", css_class="animated-heading blog-heading", extra=media)


ARTICLES.sort(key=lambda article: article["date"], reverse=True)
article_cards = ''.join(article_card(article) for article in ARTICLES)
pages["blog"] = page(
    "blog", "Le blog du PHB",
    blog_heading()
    + f'<section class="container section after-heading news-list"><div class="news-grid">{article_cards}</div></section>',
    description="Le blog du PHB : portraits, histoires et coulisses du Ploufragan Handball près de Saint-Brieuc."
)
for article in ARTICLES:
    pages[f'articles/{article["slug"]}'] = article_page(article)


GALLERY_PREVIEWS = json.loads((DATA / "gallery_previews.json").read_text(encoding="utf-8"))
GALLERY_IMAGE_SIZES = "(max-width:520px) calc(100vw - 40px), (max-width:780px) calc(100vw - 64px), (max-width:1023px) 320px, 240px"


def gallery_index_card(entry, first=False):
    preview = GALLERY_PREVIEWS.get(entry["cover"])
    src = preview["960"]["src"] if preview else entry["cover"]
    responsive = f' srcset="{preview["480"]["src"]} 480w, {preview["960"]["src"]} 960w" sizes="{GALLERY_IMAGE_SIZES}"' if preview else ""
    loading = 'loading="eager" fetchpriority="high"' if first else 'loading="lazy" fetchpriority="low"'
    reveal = " data-reveal data-gallery-critical" if first else " data-reveal"
    return f'''<a class="gallery-index-card" href="{escape(entry['href'], quote=True)}"{reveal}><figure><img src="{escape(src, quote=True)}"{responsive} alt="{escape(entry['alt'], quote=True)}" width="{entry['cover_width']}" height="{entry['cover_height']}" {loading} decoding="async"></figure><div class="gallery-index-copy"><p class="eyebrow">{escape(entry['eyebrow'])} <span>· {escape(entry['meta'])}</span></p><h2>{escape(entry['title'])}</h2><p>{escape(entry['intro'])}</p><span class="text-link">{escape(entry['cta'])} <svg class="phb-ui-icon phb-ui-arrow" width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false"><path d="M6 3h15v15h-3V8.12L5.12 21 3 18.88 15.88 6H6z"/></svg></span></div></a>'''


def gallery_album_page(album):
    total = len(album["photos"])
    slides = []
    thumbnails = []
    for index, photo in enumerate(album["photos"]):
        loading = "eager" if index == 0 else "lazy"
        priority = ' fetchpriority="high"' if index == 0 else ""
        alt = f"Seniors masculins 1 du Ploufragan Handball face au Pays de Dinan — photo {photo['number']}"
        slides.append(
            f'''<figure class="photo-carousel-slide" data-photo-slide data-original-url="{escape(photo['original_url'], quote=True)}" data-original-name="{escape(photo['original_name'], quote=True)}"><img src="{escape(photo['src'], quote=True)}" alt="{escape(alt, quote=True)}" width="{photo['width']}" height="{photo['height']}" loading="{loading}" decoding="async"{priority}><figcaption>PHB Seniors 1 · Pays de Dinan · {article_date(album['date'])}</figcaption></figure>'''
        )
        current = ' aria-current="true"' if index == 0 else ""
        thumbnails.append(
            f'''<button class="photo-carousel-thumb" type="button" data-photo-thumb data-photo-index="{index}" aria-label="Afficher la photo {index + 1}"{current}><img src="{escape(photo['thumb'], quote=True)}" alt="" width="200" height="130" loading="lazy" decoding="async"></button>'''
        )
    disabled = " disabled" if total < 2 else ""
    first_original_url = escape(album["photos"][0]["original_url"], quote=True)
    first_original_name = escape(album["photos"][0]["original_name"], quote=True)
    album_heading = heading(
        "SENIORS 1 <em>À PAYS DE DINAN</em>",
        album["title"],
        album["intro"],
        back=("galerie.html", "Galerie photo"),
        css_class="gallery-album-heading",
    )
    body = album_heading + f'''<section class="container section after-heading gallery-album" aria-labelledby="gallery-carousel-title"><div class="gallery-album-intro" data-reveal><div><p class="eyebrow">AU CŒUR DU MATCH</p><h2 id="gallery-carousel-title">LE MATCH <em>EN IMAGES</em></h2></div></div><div class="photo-carousel" data-photo-carousel data-reveal><div class="photo-carousel-topbar"><span class="photo-carousel-counter" data-photo-count aria-live="polite">1 / {total}</span><a class="photo-carousel-download" data-photo-download href="{first_original_url}" download="{first_original_name}" aria-label="Télécharger la photo 1 en qualité originale"><svg aria-hidden="true" viewBox="0 0 24 24"><path d="M12 3v11m0 0 4-4m-4 4-4-4M5 18v2h14v-2"/></svg></a></div><div class="photo-carousel-track" data-photo-track tabindex="0" role="region" aria-roledescription="carrousel" aria-label="Photos du match des Seniors 1 à Pays de Dinan">{''.join(slides)}</div><div class="photo-carousel-thumbnails-shell"><button class="photo-carousel-thumb-nav is-prev" type="button" data-photo-thumb-prev aria-label="Miniatures précédentes" disabled>←</button><div class="photo-carousel-thumbnails" data-photo-thumbnails aria-label="Miniatures des photos">{''.join(thumbnails)}</div><button class="photo-carousel-thumb-nav is-next" type="button" data-photo-thumb-next aria-label="Miniatures suivantes">→</button></div><div class="photo-carousel-footer"><div class="photo-carousel-progress" aria-hidden="true"><span data-photo-progress style="--gallery-progress:{100 / max(total, 1):.4f}%"></span></div><div class="photo-carousel-controls"><button type="button" data-photo-prev aria-label="Photo précédente"{disabled}>←</button><button type="button" data-photo-next aria-label="Photo suivante"{disabled}>→</button></div></div></div><aside class="gallery-credit" data-reveal><div><p class="eyebrow">CRÉDIT PHOTOS</p><h2>UN GRAND <em>MERCI</em></h2></div><p>{escape(album['credit_note'])}</p></aside><div class="gallery-back"><a class="text-link" href="galerie.html">← Retour aux galeries</a></div></section>'''
    document = page(
        f"galeries/{album['slug']}", album["title"], body, active="galerie",
        body_page="galerie", social_image=("assets/og/galerie-pays-de-dinan.jpg", 1200, 630, "Match des Seniors masculins 1 du PHB à Pays de Dinan"),
    )
    return prefix_article_paths(document)


gallery_hub_entries = []
for slug in ("seniors-masculins-1", "seniors-masculins-2", "u13-filles", "u13-garcons", "u15-filles", "u18-garcons", "u11-mixte"):
    config = YOUTH_GALLERIES[slug]
    first_photo = config["photos"][0]
    label = config["label"]
    albums = config.get("albums", [config])
    photo_count = sum(len(album["photos"]) for album in albums)
    album_label = "album" if len(albums) == 1 else "albums"
    gallery_hub_entries.append({
        "href": f"{slug}.html#{slug}-gallery-title",
        "cover": f"assets/{slug}/gallery/{first_photo['file']}",
        "cover_width": first_photo["width"],
        "cover_height": first_photo["height"],
        "alt": f"{label} du Ploufragan Handball en match",
        "eyebrow": "SENIORS" if slug.startswith("seniors-") else "ÉQUIPES JEUNES",
        "meta": f"{len(albums)} {album_label} · {photo_count} photos",
        "title": f"{label} en images",
        "intro": f"Retrouvez le carrousel et les miniatures des photos de match des {label}.",
        "cta": "OUVRIR L’ALBUM",
    })
for album in sorted(GALLERIES, key=lambda item: item["date"], reverse=True):
    gallery_hub_entries.append({
        "href": f"galeries/{album['slug']}.html",
        "date": album["date"],
        "cover": album["cover"],
        "cover_width": album["cover_width"],
        "cover_height": album["cover_height"],
        "alt": "Match des Seniors masculins 1 du PHB à Pays de Dinan",
        "eyebrow": album["eyebrow"],
        "meta": f"{len(album['photos'])} photos · {article_date(album['date'])}",
        "title": album["title"],
        "intro": album["intro"],
        "cta": "OUVRIR L’ALBUM",
    })
gallery_hub_entries.append({
    "href": "stage-ete.html#souvenirs", "cover": "assets/stage-ete/photo-003.webp",
    "cover_width": 1400, "cover_height": 1050, "alt": "Le groupe du stage PHB à Guerlédan",
    "eyebrow": "LA VIE DU CLUB", "meta": "194 photos · 8 vidéos · juillet 2026",
    "title": "Le stage d’été à Guerlédan", "intro": "Handball et aventures : revivez la première édition du stage PHB.",
    "cta": "REVIVRE LE STAGE",
})
gallery_cards = ''.join(gallery_index_card(entry, first=index == 0) for index, entry in enumerate(gallery_hub_entries))
gallery_heading_media = heading_video(
    "assets/videos/galerie-animation.mp4",
    "assets/videos/galerie-animation-first.webp",
    "data-gallery-logo-video",
    "gallery-intro-media",
).replace('data-heading-video ', '').replace('preload="metadata"', 'preload="none"').replace('<source src=', '<source data-src=')
gallery_heading_preview = GALLERY_PREVIEWS["assets/galeries/seniors-1-pays-de-dinan-2026/photo-36.webp"]["480"]["src"]
gallery_mobile_head = (
    f'<link rel="preload" as="image" href="{gallery_heading_preview}" media="(max-width:850px)">'
    f'<style>@media(max-width:850px){{body[data-page="galerie"] .gallery-heading{{--page-heading-photo:url("/{gallery_heading_preview}")}}[data-gallery-critical]{{opacity:1!important;transform:none!important;transition:none!important}}}}</style>'
    '<script src="assets/gallery-performance.js?v=20261007-1" defer></script>'
)
pages["galerie"] = page(
    "galerie", "Galerie photo",
    heading("GALERIE <em>PHOTO</em>", "Galerie photo", "Les matchs et les temps forts du Ploufragan Handball en images.",
            css_class="animated-heading gallery-heading", extra=gallery_heading_media).replace(" data-reveal", " data-reveal data-gallery-critical")
    + f'''<section class="container section after-heading gallery-index"><div class="gallery-index-grid">{gallery_cards}</div></section>''',
    extra_head=gallery_mobile_head,
)
for gallery in GALLERIES:
    pages[f"galeries/{gallery['slug']}"] = gallery_album_page(gallery)

contact_info='''<div class="contact-details"><div><span class="contact-icon" aria-hidden="true"><svg viewBox="0 0 24 24"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="m3 6 9 7 9-7"/></svg></span><span class="eyebrow">E-MAIL</span><a href="mailto:ploufraganhandball@gmail.com">ploufraganhandball@gmail.com</a></div><div><span class="contact-icon" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M7 3H4a1 1 0 0 0-1 1c0 9.4 7.6 17 17 17a1 1 0 0 0 1-1v-3l-5-2-2 3a15 15 0 0 1-8-8l3-2-2-5Z"/></svg></span><span class="eyebrow">TÉLÉPHONE</span><a href="tel:+33636618800">06 36 61 88 00</a></div><div><span class="contact-icon" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M19 10c0 5-7 11-7 11S5 15 5 10a7 7 0 0 1 14 0Z"/><circle cx="12" cy="10" r="2"/></svg></span><span class="eyebrow">ADRESSE</span><p>Complexe sportif du Haut-Champ<br>Allée des Glénan<br>22440 Ploufragan</p></div></div>'''
pages["contact"]=page("contact","Contact et accès",heading("CONTACT <em>& ACCÈS</em>","Contact")+f'''<section class="container section after-heading"><div class="contact-layout"><div class="information-panel" data-reveal><h2>COORDONNÉES DU CLUB</h2>{contact_info}</div><div>{locations}</div></div></section>''')

from scripts.mon_phb_page import build_dashboard
personal_panini = {}
for personal_team in ("u13-filles", "u18-garcons", "u15-garcons", "seniors-feminines", "seniors-masculins-1", "seniors-masculins-2"):
    personal_source = pages["seniors-masculins"] if personal_team == "seniors-masculins-1" else pages[personal_team]
    personal_cards = re.findall(r'<button\b[^>]*\b(?:data-player-card|data-u13-card)\b[^>]*>.*?</button>', personal_source, re.S)
    personal_panini.setdefault(personal_team, []).extend(personal_cards)
pages["mon-phb"] = page(
    "mon-phb", "Mon PHB · Mon espace personnalisé",
    build_dashboard(CATEGORIES, RESULTS, ARTICLES, gallery_hub_entries, TEAM_DUTIES, GALLERY_PREVIEWS, personal_panini, YOUTH_GALLERIES, GALLERIES, TEAM_LOGOS, TEAM_LOGO_IDS),
    active="mon-phb",
    description="Composez votre espace Mon PHB : vos équipes, prochains matchs, résultats, photos, entraînements et permanences. Sans compte, vos choix sont mémorisés sur votre navigateur.",
    extra_head='<link rel="stylesheet" href="assets/mon-phb.css?v=20261008-2"><link rel="stylesheet" href="assets/mon-phb-space.css?v=20261008-2"><link rel="stylesheet" href="assets/mon-phb-studio.css?v=20261008-4"><link rel="stylesheet" href="assets/mon-phb-life.css?v=20261008-3"><link rel="stylesheet" href="assets/legendes.css?v=20261008-8"><script src="assets/mon-phb.js?v=20261010-2" defer></script><script src="assets/mon-phb-viewer.js?v=20261010-2" defer></script><script src="assets/mon-phb-studio.js?v=20261008-6" defer></script><script src="assets/legendes.js?v=20261008-2" defer></script>',
)

legal = '''<section class="container section after-heading legal-content"><div class="information-panel"><h2>ÉDITEUR DU SITE</h2><p>Ploufragan Handball, association déclarée. SIREN : 534 810 460 · RNA : W224002757.</p><p>Siège social : Pôle associatif, 22 rue de la Mairie, 22440 Ploufragan.</p><p>Directeur de la publication : Josselin Mear.</p><p>Contact : <a href="mailto:ploufraganhandball@gmail.com">ploufraganhandball@gmail.com</a> · <a href="tel:+33636618800">06 36 61 88 00</a>.</p><p>Lieu d’activité : complexe sportif du Haut-Champ, allée des Glénan, 22440 Ploufragan.</p></div><div class="information-panel"><h2>HÉBERGEMENT</h2><p>Site publié avec GitHub Pages, service de GitHub, Inc., 88 Colin P. Kelly Jr. St., San Francisco, CA 94107, États-Unis. Le nom de domaine est géré via OVHcloud.</p><p><a href="https://docs.github.com/fr/pages/getting-started-with-github-pages/what-is-github-pages" target="_blank" rel="noopener noreferrer">Informations GitHub Pages <svg class="phb-ui-icon phb-ui-arrow" width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false"><path d="M6 3h15v15h-3V8.12L5.12 21 3 18.88 15.88 6H6z"/></svg></a></p></div><div class="information-panel"><h2>CONTENUS</h2><p>Textes, photographies et logos sont utilisés pour présenter les activités du club et de ses partenaires. Pour toute question relative à un contenu ou à un droit à l’image, contactez l’association.</p></div></section>'''
pages["mentions-legales"] = page("mentions-legales", "Mentions légales", heading("MENTIONS <em>LÉGALES</em>", "Mentions légales") + legal)
privacy = '''<section class="container section after-heading legal-content"><div class="information-panel"><h2>VOS DONNÉES</h2><p>Ce site ne propose pas de formulaire de contact et ne dépose pas de cookie de mesure d’audience propre au club. GitHub Pages conserve l’adresse IP des visiteurs pour la sécurité du service. Si vous écrivez au club par courriel ou l’appelez, l’association utilise les informations que vous lui communiquez pour répondre à votre demande et traiter, le cas échéant, une inscription.</p><p>Pour demander l’accès, la rectification ou la suppression de vos informations, écrivez à <a href="mailto:ploufraganhandball@gmail.com">ploufraganhandball@gmail.com</a>. Vous pouvez également saisir la <a href="https://www.cnil.fr/fr/plaintes" target="_blank" rel="noopener noreferrer">CNIL <svg class="phb-ui-icon phb-ui-arrow" width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false"><path d="M6 3h15v15h-3V8.12L5.12 21 3 18.88 15.88 6H6z"/></svg></a>.</p></div><div class="information-panel"><h2>SERVICES EXTERNES</h2><p>Les polices du site sont hébergées sur le domaine du club. En ouvrant un lien vers FFHandball, les réseaux sociaux, Google Maps, Google Play, l’App Store ou la boutique, vous quittez le site du club ; ces services appliquent leurs propres politiques de confidentialité.</p></div><div class="information-panel"><h2>DURÉE DE CONSERVATION</h2><p>La durée de conservation des échanges adressés au club dépend de leur objet. Pour connaître celle qui s’applique à votre demande, contactez l’association.</p></div></section>'''
privacy = privacy.replace('</section>', '<div class="information-panel"><h2>MON PHB</h2><p>Si vous composez un espace Mon PHB, vos choix d’équipes, de modules et leur ordre sont enregistrés dans le stockage local de votre navigateur. Ces préférences ne sont pas envoyées au club et ne sont pas synchronisées entre appareils. Aucun compte n’est créé.</p><p>Vous pouvez modifier ou effacer ces choix avec les boutons de la page Mon PHB, ou en effaçant les données du site dans votre navigateur. Si le stockage est indisponible, l’espace fonctionne uniquement pendant la visite.</p></div></section>')
pages["confidentialite"] = page("confidentialite", "Confidentialité", heading("VIE <em>PRIVÉE</em>", "Confidentialité") + privacy)
pages["404"]=page("404","Page introuvable",heading("PAGE <em>INTROUVABLE</em>","Page introuvable")+f'<section class="container section after-heading"><p>Cette adresse ne correspond à aucune page du site.</p><div class="actions">{button("Accueil","/")}</div></section>')

from stage_page import stage_body
from kalon_page import kalon_body
pages["kalon-2027"] = page("kalon-2027", "Kalon Breizh Cup 2027 · U13 garçons", kalon_body(), active="kalon-2027", extra_head='<link rel="stylesheet" href="assets/kalon.css?v=20261120-5">')
pages["stage-ete"] = page(
    "stage-ete", "Stage d’été PHB à Guerlédan", stage_body(ROOT), active="entrainements",
    page_title="Stage handball été 2027 à Guerlédan · U13 et U15 | PHB",
    social_image=("assets/og/stage-ete.jpg", 1200, 630, "Le groupe du stage d’été PHB à Guerlédan"),
    description="Stage d’été du Ploufragan Handball à Guerlédan pour les filles et garçons des catégories U13 et U15. Revivez 2026 en photos et vidéos et découvrez la prochaine édition 2027.",
    extra_head='<link rel="stylesheet" href="assets/stage-ete.css?v=20261012-1"><link rel="stylesheet" href="assets/stage-2027.css?v=20261120-2"><script src="assets/stage-ete.js?v=20261012-1" defer></script>',
)
pages["stage-ete"] = re.sub(r'<a class="footer-social-link instagram".*?</a>', '', pages["stage-ete"])
stage_promo = '''<section class="container section"><div class="team-article-entry"><div><p class="eyebrow">ÉTÉ 2027 · U13 & U15 · FILLES & GARÇONS</p><h2>CAP SUR <em>GUERLÉDAN</em></h2><p>Une semaine de handball et d’activités de plein air à Guerlédan. Retrouvez les photos et les vidéos de 2026, ainsi que les informations sur la prochaine édition.</p></div><a class="button" href="stage-ete.html">DÉCOUVRIR LE STAGE <svg class="phb-ui-icon phb-ui-arrow" width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false"><path d="M6 3h15v15h-3V8.12L5.12 21 3 18.88 15.88 6H6z"/></svg></a></div></section>'''
pages["index"] = pages["index"].replace('</main>', stage_promo + '</main>')
for slug, content in pages.items():
    target = ROOT / (slug + ".html")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
# Keep links shared before the rename usable without indexing duplicate content.
(ROOT / "actualites.html").write_text(
    f'<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="phb-build" content="{BUILD_ID}"><title>Blog du PHB</title>'
    '<link rel="canonical" href="https://ploufragan-handball.fr/blog.html">'
    '<meta name="robots" content="noindex,follow">'
    '<meta http-equiv="refresh" content="0; url=blog.html"></head>'
    '<body><p>Le blog du PHB est désormais à l’adresse <a href="blog.html">blog.html</a>.</p></body></html>',
    encoding="utf-8",
)
public_slugs = [slug for slug in pages if slug != "404" and not slug.startswith("permanences-")]
sitemap_urls = ''.join(
    f'<url><loc>{SITE_URL if slug == "index" else SITE_URL + slug + ".html"}</loc></url>'
    for slug in public_slugs
)
(ROOT / "sitemap.xml").write_text(
    '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + sitemap_urls + '</urlset>',
    encoding="utf-8",
)
(ROOT / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {SITE_URL}sitemap.xml\n", encoding="utf-8")
print(f"Generated {len(pages)} HTML pages, {len(PRODUCTS)} products and {len(RESULTS['teams'])} competitions. PHB build: {BUILD_ID}")

# The downloadable timetable shares the source data with the on-page table.
from xml.sax.saxutils import escape as xml_escape
svg_lines = ['<svg xmlns="http://www.w3.org/2000/svg" width="1040" height="1220" viewBox="0 0 1040 1220" role="img" aria-labelledby="title description">',
             f'<title id="title">Planning des entraînements du Ploufragan Handball {SEASON}</title>',
             '<desc id="description">Horaires par catégorie et lieux d’entraînement</desc>',
             '<rect width="1040" height="1220" fill="#111116"/>',
             '<path d="M0 0H1040V14H0ZM0 1205H1040V1220H0Z" fill="#ed0719"/>',
             '<text x="55" y="78" fill="#ed0719" font-size="25" font-weight="800" font-family="Arial,sans-serif" letter-spacing="4">PLOUFRAGAN HANDBALL</text>',
             '<text x="55" y="149" fill="white" font-size="66" font-weight="900" font-family="Arial,sans-serif">ENTRAÎNEMENTS</text>',
             f'<text x="58" y="190" fill="#c7c7cd" font-size="23" font-family="Arial,sans-serif">SAISON {SEASON_DISPLAY}</text>',
             '<path d="M55 221H985" stroke="#ed0719" stroke-width="3"/>',
             '<text x="55" y="254" fill="#aaaab2" font-size="19" font-weight="700" font-family="Arial,sans-serif">CATÉGORIE</text>',
             '<text x="350" y="254" fill="#aaaab2" font-size="19" font-weight="700" font-family="Arial,sans-serif">SÉANCE 1</text>',
             '<text x="685" y="254" fill="#aaaab2" font-size="19" font-weight="700" font-family="Arial,sans-serif">SÉANCE 2</text>']
for index, (name, _, slots) in enumerate(SCHEDULE):
    y = 291 + index * 75
    if index % 2 == 0:
        svg_lines.append(f'<rect x="45" y="{y - 26}" width="950" height="72" fill="#1c1c23"/>')
    svg_lines.append(f'<text x="55" y="{y + 1}" fill="white" font-size="22" font-weight="800" font-family="Arial,sans-serif">{xml_escape(name)}</text>')
    for column, (day, time, venue) in enumerate(slots):
        x = 350 + column * 335
        svg_lines.append(f'<text x="{x}" y="{y - 4}" fill="white" font-size="20" font-weight="700" font-family="Arial,sans-serif">{xml_escape(day)} {xml_escape(time)}</text>')
        svg_lines.append(f'<text x="{x}" y="{y + 24}" fill="#ff4353" font-size="18" font-family="Arial,sans-serif">{xml_escape(venue)}</text>')
svg_lines += ['<path d="M55 1100H985" stroke="#ed0719" stroke-width="2"/>',
              '<text x="55" y="1138" fill="#c7c7cd" font-size="18" font-family="Arial,sans-serif">Hoëdic / Belle-Île : Haut-Champ, Ploufragan</text>',
              '<text x="55" y="1168" fill="#c7c7cd" font-size="18" font-family="Arial,sans-serif">Marcel Paul : 13 rue de Merlet · Trégueux : école Pasteur</text>',
              '</svg>']
(ROOT / PLANNING_ASSET).write_text("\n".join(svg_lines), encoding="utf-8")

# Generate compact browser assets from their readable sources.
subprocess.run(["node", str(ROOT / "scripts/minify_assets.mjs")], cwd=ROOT, check=True)
