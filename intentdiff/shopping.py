"""Closed vocabulary for high-confidence shopping spans, plus a residual check."""
from decimal import Decimal
import re

from intentdiff.schema import Constraint

# Explicit inflections avoid stemming unrelated products into the same identity.
PRODUCTS = {
    "torch": "torch|torches|flashlight|flashlights",
    "sofa": "sofa|sofas|couch|couches",
    "mug": "mug|mugs", "cup": "cup|cups", "glass": "drinking glass|drinking glasses",
    "jug": "jug|jugs|pitcher|pitchers", "beanie": "beanie|beanies",
    "t-shirt": "t-shirt|t-shirts|tshirt|tshirts|tee|tees",
    "shirt": "shirt|shirts", "trousers": "pants|trousers",
    "backpack": "backpack|backpacks|rucksack|rucksacks",
    "binder clip": "binder clip|binder clips",
    "trash can": "trash can|trash cans|garbage can|dustbin",
    "frying pan": "frying pan|frying pans|skillet|skillets",
    "mobile phone": "mobile phone|mobile phones|smartphone|smartphones",
    "earbuds": "earbuds|earbuds set", "tv": "television|tv",
    "sneakers": "sneakers|trainers", "knife": "knife|knives",
    "watch": "watch|watches", "box": "box|boxes", "scarf": "scarf|scarves",
}
for word in (
    "raincoat cereal shower bag bottle tumbler kettle bowl plate pan pot vase tray spoon fork towel napkin pillow cushion "
    "blanket rug mat curtain blanket sheet cover glove sock jacket coat hoodie sweater hat cap fleece "
    "lamp lantern fan heater iron charger cable adapter camera speaker mouse tablet phone laptop "
    "monitor printer pen pencil marker notebook folder envelope sticker candle brush comb soap "
    "basket rack chair table desk stool cabinet mirror clock radio blender grinder drill tricycle "
    "helmet pump umbrella tent suitcase wallet belt sandal boot shoe ring earring strap case "
    "container jar lid flask alarm ladder scale cooler purifier diffuser holder stand plug socket "
    "projector router scale quilt apron blanket sponge coaster cushion organizer mat"
).split():
    PRODUCTS.setdefault(word, word + "|" + word + "s")
NAMES = {name: base for base, forms in PRODUCTS.items() for name in forms.split("|")}
COLORS = set("red pink blue green black white brown grey gray yellow beige orange purple navy violet silver gold teal maroon".split())
MATERIALS = set("cotton wool linen polyester nylon silk leather bamboo ceramic porcelain glass plastic steel brass copper cork rubber silicone wood wooden denim canvas".split())
ATTRS = set("waterproof rechargeable cordless wired wireless insulated foldable adjustable sleeveless reusable washable portable electric manual padded nonstick".split())
WORDS = re.compile(r"\b(?:" + "|".join(map(re.escape, sorted(
    set(NAMES) | COLORS | MATERIALS | ATTRS, key=lambda k: (-len(k), k)))) + r")\b", re.I)
NUMS = "zero one two three four five six seven eight nine ten eleven twelve".split()
COUNT = re.compile(
    rf"\b(?:(?P<package>set|pack|bundle|box)\s+of\s+)?(?P<n>\d+|{'|'.join(NUMS)})"
    r"(?:(?:-|\s+)(?P<suffix>packs?|pieces?|pcs|sets?)\b|\b)", re.I)
NEG = re.compile(r"\b(?:not|except|without|excluding|no|avoid|skip)(?:\s+(?:a|the|any))?\s*$", re.I)
IGNORE = set(("a an the i we me my want need looking for find show please get give can you am like "
              "in on with that is are of and from made material color colour price budget priced "
              "weigh weighs weighing holds holding capacity tall wide rated have has "
              "shelf bookcase kitchen mixing travel running hotels apartments flights restaurants "
              "clinics jobs cafes rooms lunch spots software engineer data analyst desserts "
              "laptops tablets headphones shoes only clock clocks").split())


def enrich(query, consumed, add, unresolved, identity):
    def free(m):
        return not any(m.start() < b and a < m.end() for a,b in consumed)

    for m in COUNT.finditer(query):
        if not free(m):
            continue
        tail = query[m.end():].lstrip()
        product = WORDS.match(tail)
        if not (m["package"] or m["suffix"] or product):
            continue
        before = query[:m.start()]
        if re.search(r"(?:\b(?:about|around|than|least|most|under|over|between|to)|[\d./<>±–-])\s*$",before,re.I):
            unresolved.add("quantity")
            continue
        n = m["n"].lower()
        value = Decimal(NUMS.index(n) if n in NUMS else n)
        if not value or m["package"] and m["suffix"]:
            unresolved.add("quantity")
            continue
        suffix = (m["suffix"] or "").lower()
        unit = "pieces" if suffix.startswith(("piece","pc")) else "items"
        add(Constraint("quantity","==",value,unit,"require",m.group()),m.span())
        if m["package"] or suffix.startswith(("pack","set")):
            kind = "box" if (m["package"] or "").lower()=="box" else "bundle"
            add(Constraint("packaging","==",kind,None,"require",m.group()),m.span())

    for m in WORDS.finditer(query):
        if not free(m):
            continue
        word = m.group().lower()
        if word in COLORS:
            field = "color"
        elif word in MATERIALS:
            field = "material"
        elif word in ATTRS:
            field = "feature"
        else:
            field = "product"
        value = NAMES.get(word, {"gray":"grey","wooden":"wood"}.get(word,word))
        before = query[:m.start()]
        if not identity and (field == "product" or word == "wireless"):
            continue
        if re.search(r"\b(?:genuine|must be|or|except|unless)\s+$",before,re.I):
            unresolved.add(field)
            continue
        if "feature" in unresolved and field == "product" and before.strip():
            continue
        if NEG.search(before):
            unresolved.add("feature")
            continue
        span = m.span()
        if field=="material":
            prefix = re.search(r"\bmade\s+(?:of|from)\s+$",before,re.I)
            suffix = re.match(r"\s+material\b",query[m.end():],re.I)
            if prefix:
                span = (prefix.start(),m.end())
            elif suffix:
                span = (m.start(),m.end()+suffix.end())
            purity = re.search(r"\b(?:pure\s+|100\s*%\s*)$",before,re.I)
            if purity:
                span = (purity.start(),m.end())
                add(Constraint("purity","==",value,None,"require",query[slice(*span)]),span)
        add(Constraint(field,"==",value,None,"require",query[slice(*span)]),span)


def residual(query, consumed):
    text = list(query)
    for a,b in consumed:
        text[a:b] = " "*(b-a)
    rest = "".join(text).lower()
    tokens = re.findall(r"[\w]+(?:-[\w]+)*|[^\s.,?!'\"“”]",rest)
    return " ".join(t for t in tokens if t not in IGNORE)
