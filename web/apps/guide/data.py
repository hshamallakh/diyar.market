"""Starter data for the developers guide.

Collected from each developer's official website in November 2026. Phone numbers and project
lists change — admins can correct everything in Site admin → Database tables → Buyer's guide.
"""
from datetime import date

CHECKED = date(2026, 11, 13)

DEVELOPERS = [
    {"name": "Talaat Moustafa Group (TMG)", "slug": "tmg", "website": "https://talaatmoustafa.com", "hotline": "19691",
     "email": "TMGH@tmg.com.eg",
     "about": "One of Egypt's largest developers, known for whole cities such as Madinaty and Al Rehab in East Cairo.",
     "projects": [
         ("Madinaty", "east_cairo", "New Cairo", "City", "https://talaatmoustafa.com/communities/madinaty-new-cairo/"),
         ("Privado, Madinaty", "east_cairo", "New Cairo", "Residential", "https://talaatmoustafa.com/communities/privado-madinaty-new-cairo/"),
         ("Al Rehab", "east_cairo", "New Cairo", "City", "https://talaatmoustafa.com/communities/al-rehab-new-cairo/"),
         ("Eden, Al Rehab", "east_cairo", "New Cairo", "Residential", "https://talaatmoustafa.com/communities/eden-al-rehab-city/"),
         ("Noor Smart City", "new_capital", "Capital Gardens", "City", "https://talaatmoustafa.com/communities/noor-city-capital-gardens/"),
         ("Celia", "new_capital", "New Capital", "Residential", "https://talaatmoustafa.com/communities/celia-new-capital/"),
         ("Al Rabwa", "west_cairo", "Sheikh Zayed", "Villas", "https://talaatmoustafa.com/communities/al-rabwa-sheikh-zayed/"),
         ("May Fair", "east_cairo", "El Shorouk", "Residential", "https://talaatmoustafa.com/communities/may-fair-al-sherouq-city/"),
         ("SouthMED", "north_coast", "Km 165 Alexandria–Matrouh road", "Resort city", "https://talaatmoustafa.com/communities/southmed/"),
         ("Virginia Beach", "north_coast", "North Coast", "Resort", "https://talaatmoustafa.com/communities/virginia-beach-north-coast-2/"),
         ("Sharm Bay", "sinai", "Sharm El Sheikh", "Resort", "https://sharm-bay.com/"),
     ]},
    {"name": "Emaar Misr", "slug": "emaar-misr", "website": "https://www.emaarmisr.com", "hotline": "16116",
     "contact_note": "From abroad: +202 16116. Contact form on the website.",
     "about": "Egyptian arm of Emaar Properties, developer of Uptown Cairo, Mivida and Marassi.",
     "projects": [
         ("Mivida", "east_cairo", "New Cairo", "Apartments & villas", "https://www.emaarmisr.com/our-communities/mivida-new-cairo/"),
         ("Mivida Gardens", "east_cairo", "New Cairo", "Apartments & villas", "https://www.emaarmisr.com/our-communities/mivida-gardens/"),
         ("Uptown Cairo", "central_cairo", "Mokattam", "Apartments & villas", "https://www.emaarmisr.com/our-communities/uptown-cairo/"),
         ("Cairo Gate", "west_cairo", "Sheikh Zayed", "Mixed use", "https://www.emaarmisr.com/our-communities/cairo-gate/"),
         ("Belle Vie", "west_cairo", "West Cairo", "Residential", "https://www.emaarmisr.com/our-communities/belle-vie/"),
         ("Marassi North Coast", "north_coast", "Sidi Abdel Rahman", "Resort", "https://www.emaarmisr.com/our-communities/marassi-north-coast/"),
         ("Soul", "north_coast", "Sidi Abdel Rahman", "Resort", "https://www.emaarmisr.com/our-communities/soul/"),
         ("Marassi Red Sea", "red_sea", "Red Sea", "Resort", "https://www.emaarmisr.com/our-communities/marassi-red-sea/"),
     ]},
    {"name": "SODIC", "slug": "sodic", "website": "https://www.sodic.com", "hotline": "16220", "email": "info@sodic.com",
     "contact_note": "From abroad: +20 2 3827 0398.",
     "about": "Listed developer with large communities in East and West Cairo and resorts on the North Coast.",
     "projects": [
         ("SODIC East", "east_cairo", "East Cairo", "Apartments & villas", "https://www.sodic.com/our-developments/sodic-east"),
         ("Eastvale", "east_cairo", "East Cairo", "Residential", "https://www.sodic.com/our-developments/eastvale"),
         ("V Residences", "east_cairo", "East Cairo", "Apartments", "https://www.sodic.com/our-developments/v-residences"),
         ("SODIC New Zayed", "west_cairo", "Sheikh Zayed", "Residential", "https://www.sodic.com/our-developments/sodic-new-zayed"),
         ("The Estates Residences", "west_cairo", "Sheikh Zayed", "Residential", "https://www.sodic.com/our-developments/the-estates-residences"),
         ("Caesar", "north_coast", "North Coast", "Resort", "https://www.sodic.com/our-developments/caesar"),
         ("June", "north_coast", "North Coast", "Resort", "https://www.sodic.com/our-developments/june"),
         ("Ogami", "north_coast", "North Coast", "Resort", "https://www.sodic.com/our-developments/ogami"),
     ]},
    {"name": "Palm Hills Developments", "slug": "palm-hills", "website": "https://www.palmhillsdevelopments.com", "hotline": "19743",
     "about": "Developer of Badya in 6th of October and the Hacienda resorts on the North Coast.",
     "projects": [
         ("Badya", "west_cairo", "6th of October", "City", ""),
         ("Palm Hills One", "west_cairo", "West Cairo", "Residential", ""),
         ("The Crown Extension", "west_cairo", "West Cairo", "Residential", ""),
         ("Village de la Capitale", "new_capital", "New Capital", "Residential", ""),
         ("Hacienda Heneish", "north_coast", "Sidi Heneish", "Resort", ""),
         ("Hacienda Blue", "north_coast", "North Coast", "Resort", ""),
     ]},
    {"name": "Mountain View", "slug": "mountain-view", "website": "https://www.mountainviewegypt.com", "hotline": "16201",
     "email": "customerservice@mountainviewegypt.com",
     "about": "Known for its iCity communities in New Cairo and 6th of October and resorts in Ras El Hekma.",
     "projects": [
         ("Mountain View iCity New Cairo", "east_cairo", "New Cairo", "Apartments & villas", "https://www.mountainviewegypt.com/projects/icity-new-cairo"),
         ("Aliva", "east_cairo", "New Cairo", "Residential", "https://www.mountainviewegypt.com/projects/aliva"),
         ("Mountain View 1", "east_cairo", "New Cairo", "Villas", "https://www.mountainviewegypt.com/projects/mountainview-1"),
         ("Mountain View 1.1", "east_cairo", "New Cairo", "Villas", "https://www.mountainviewegypt.com/projects/mountainview1.1"),
         ("Mountain View iCity October", "west_cairo", "6th of October", "Apartments & villas", "https://www.mountainviewegypt.com/projects/icity-october"),
         ("EVIA – MV Ras El Hekma", "north_coast", "Ras El Hekma", "Resort", "https://www.mountainviewegypt.com/projects/evia"),
     ]},
    {"name": "Ora Developers", "slug": "ora", "website": "https://oradevelopers.com", "email": "info@oradevelopers.com",
     "contact_note": "Contact form on the website.",
     "about": "Developer of the ZED towers and communities and Silversands on the North Coast.",
     "projects": [
         ("ZED El Sheikh Zayed", "west_cairo", "Sheikh Zayed", "Mixed use", "https://oradevelopers.com/properties/zed-elsheikh-zayed"),
         ("ZED East", "east_cairo", "New Cairo", "Mixed use", "https://oradevelopers.com/properties/zed-east"),
         ("Pyramid Hills", "west_cairo", "Giza / West Cairo", "Residential", "https://oradevelopers.com/properties/pyramid-hills"),
         ("Solana", "", "", "Residential", "https://oradevelopers.com/properties/solana-by-ora"),
         ("Silversands", "north_coast", "North Coast", "Resort", "https://oradevelopers.com/properties/silversands-north-coast"),
     ]},
    {"name": "El Gouna (Orascom Development)", "slug": "el-gouna", "website": "https://www.elgouna.com", "hotline": "16595",
     "email": "sales@elgouna.com", "contact_note": "Real-estate sales line (Egypt).",
     "about": "A complete Red Sea town north of Hurghada with lagoons, marinas and many neighbourhoods.",
     "projects": [
         ("Fanadir Shores", "red_sea", "El Gouna", "Residential", "https://www.elgouna.com/live-in/neighborhoods/fanadir-shores"),
         ("Miramar Residences", "red_sea", "El Gouna", "Residential", "https://www.elgouna.com/live-in/neighborhoods/miramar-residences"),
         ("All El Gouna neighbourhoods", "red_sea", "El Gouna", "Town", "https://www.elgouna.com/live-in/neighborhoods"),
     ]},
    {"name": "Tatweer Misr", "slug": "tatweer-misr", "website": "https://www.tatweermisr.com", "hotline": "16094",
     "email": "info@tatweermisr.com", "contact_note": "Head office: +202 2792 9892.",
     "about": "Resort-focused developer: IL Monte Galala in Ain Sokhna and Fouka Bay on the North Coast.",
     "projects": [
         ("IL Monte Galala", "sokhna", "Galala", "Resort", "https://tatweermisr.com/destinations/il-monte-galala"),
         ("IL Monte Galala Marina Towers", "sokhna", "Galala", "Apartments", "https://tatweermisr.com/destinations/il-monte-galala-marina-towers"),
         ("Salt", "north_coast", "North Coast", "Resort", "https://tatweermisr.com/destinations/salt"),
         ("Fouka Bay", "north_coast", "Fouka", "Resort", "https://tatweermisr.com/destinations/"),
         ("Bloomfields", "east_cairo", "Mostakbal City", "Residential", "https://tatweermisr.com/destinations/"),
     ]},
    {"name": "Madinet Masr", "slug": "madinet-masr", "website": "https://madinetmasr.com/en", "hotline": "16750",
     "email": "CustomerService@madinetmasr.com", "about": "Formerly Madinet Nasr for Housing (MNHD); developer of Taj City and Sarai in East Cairo.",
     "projects": [
         ("Taj City", "east_cairo", "New Cairo", "Mixed use", "https://madinetmasr.com/en/projects/taj-city"),
         ("Sarai", "east_cairo", "East Cairo", "Residential", "https://madinetmasr.com/en/projects/sarai"),
         ("Zahw", "", "", "Residential", "https://madinetmasr.com/en/projects/zahw"),
         ("The Butterfly", "", "", "Residential", "https://madinetmasr.com/en/projects/the-butterfly"),
         ("Talala", "", "", "Residential", "https://madinetmasr.com/en/projects/talala"),
     ]},
    {"name": "Hyde Park Developments", "slug": "hyde-park", "website": "https://www.hydeparkdevelopments.com", "hotline": "16696",
     "about": "Developer of Hyde Park New Cairo, built around a large central park.",
     "projects": [
         ("Hyde Park New Cairo", "east_cairo", "New Cairo", "Apartments & villas", ""),
         ("Garden Lakes", "west_cairo", "West Cairo", "Residential", ""),
         ("Tawny", "west_cairo", "West Cairo", "Residential", ""),
         ("Seashore", "north_coast", "Ras El Hekma", "Resort", ""),
     ]},
    {"name": "La Vista Developments", "slug": "la-vista", "website": "https://lavista-developments.com", "hotline": "16063",
     "email": "info@lavista-developments.com", "contact_note": "From abroad: +20 12 00016063.",
     "about": "Known for its North Coast and Ain Sokhna resorts and La Vista City in the New Capital.",
     "projects": [
         ("La Vista City", "new_capital", "New Capital", "City", "https://lavista-developments.com/index.php/portfolio/la-vista-city/"),
         ("El Patio Oro", "east_cairo", "New Cairo", "Residential", "https://lavista-developments.com/index.php/portfolio/el-patio-oro/"),
         ("El Patio Vera", "west_cairo", "6th of October", "Residential", ""),
         ("El Patio Sola", "east_cairo", "El Shorouk", "Residential", ""),
         ("La Vista Bay East", "north_coast", "North Coast", "Resort", "https://lavista-developments.com/index.php/portfolio/la-vista-bay-east/"),
         ("La Vista Ras El Hikma", "north_coast", "Ras El Hekma", "Resort", "https://lavista-developments.com/index.php/portfolio/ras-el-hikma/"),
         ("La Vista Gardens", "sokhna", "Ain Sokhna", "Resort", "https://lavista-developments.com/index.php/portfolio/gardens/"),
         ("La Vista Ray", "sokhna", "Ain Sokhna", "Resort", "https://lavista-developments.com/index.php/portfolio/lavista-ray/"),
     ]},
    {"name": "City Edge Developments", "slug": "city-edge", "website": "https://cityedgedevelopments.com", "hotline": "16044",
     "email": "info@ced-eg.com", "about": "Developer working on state-backed new cities: New Alamein, New Capital, New Mansoura and more.",
     "projects": [
         ("Mazarine", "north_coast", "New Alamein", "Resort", "https://cityedgedevelopments.com/destinations/New-Alamein-City/Mazarine-Islands"),
         ("Mazarine Hub", "north_coast", "New Alamein", "Mixed use", "https://cityedgedevelopments.com/project/mazarine-hub/"),
         ("Riseville", "new_capital", "New Capital", "Residential", "https://cityedgedevelopments.com/project/riseville/"),
         ("Mamsha Central", "new_capital", "New Capital", "Residential", "https://cityedgedevelopments.com/project/mamsha-central/"),
         ("Lush Valley", "east_cairo", "New Cairo", "Residential", "https://cityedgedevelopments.com/project/lush-valley/"),
         ("V40", "east_cairo", "New Cairo", "Residential", "https://cityedgedevelopments.com/project/v40/"),
         ("Etapa", "west_cairo", "Sheikh Zayed", "Residential", "https://cityedgedevelopments.com/project/etapa/"),
         ("Marjan", "delta", "New Mansoura", "Residential", "https://cityedgedevelopments.com/project/marjan/"),
         ("Maspero Metropolis", "central_cairo", "Downtown Cairo", "Mixed use", "https://cityedgedevelopments.com/project/maspero-metropolis/"),
     ]},
    {"name": "Al Ahly Sabbour Developments", "slug": "al-ahly-sabbour", "website": "https://www.alahlysabbour.com/en", "hotline": "16033",
     "email": "communications@alahlysabbour.com", "about": "Developer with projects in Mostakbal City, West Cairo and Ras El Hekma.",
     "projects": [
         ("The Ridge", "east_cairo", "Mostakbal City", "Residential", "https://www.alahlysabbour.com/en/project/the-ridge"),
         ("Alaire", "east_cairo", "Mostakbal City", "Residential", "https://www.alahlysabbour.com/en/project/alaire"),
         ("At East", "east_cairo", "Mostakbal City", "Residential", "https://www.alahlysabbour.com/en/project/at-east"),
         ("Keeva", "west_cairo", "6th of October", "Residential", "https://www.alahlysabbour.com/en/project/keeva"),
         ("YOUD", "north_coast", "Ras El Hekma", "Resort", "https://www.alahlysabbour.com/en/project/youd"),
         ("Summer", "north_coast", "North Coast", "Resort", "https://www.alahlysabbour.com/en/project/summer"),
     ]},
    {"name": "Hassan Allam Properties", "slug": "hassan-allam", "website": "https://www.hassanallam.com",
     "hotline": "+20 2 2265 9000", "email": "info@hassanallam.com", "contact_note": "Hassan Allam group head office (Cairo).",
     "about": "Property arm of the Hassan Allam engineering group; known for Swan Lake.",
     "projects": [
         ("Swan Lake Residences", "east_cairo", "New Cairo", "Apartments & villas", ""),
         ("Swan Lake North Coast", "north_coast", "North Coast", "Resort", ""),
     ]},
]


def load(Developer, Project):
    for i, d in enumerate(DEVELOPERS):
        projects = d["projects"]
        fields = {k: v for k, v in d.items() if k not in ("projects", "slug")}
        dev, _created = Developer.objects.update_or_create(slug=d["slug"], defaults={**fields, "order": (i + 1) * 10, "checked": CHECKED})
        for j, (name, region, area, kind, url) in enumerate(projects):
            Project.objects.update_or_create(developer=dev, name=name, defaults={"region": region, "area": area, "kind": kind,
                                                                                    "url": url, "order": (j + 1) * 10})
