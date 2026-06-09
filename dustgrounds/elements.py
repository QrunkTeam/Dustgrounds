from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum, auto


class Element(IntEnum):
    EMPTY = 0
    SAND = auto()
    WATER = auto()
    LAVA = auto()
    DIRT = auto()
    GRAVEL = auto()
    SILT = auto()
    CLAY = auto()
    LOAM = auto()
    PEAT = auto()
    ASH = auto()
    CHARCOAL_DUST = auto()
    SAWDUST = auto()
    FLOUR = auto()
    SALT = auto()
    SUGAR = auto()
    BAKING_SODA = auto()
    CEMENT_POWDER = auto()
    GYPSUM_POWDER = auto()
    CHALK_DUST = auto()
    TALC = auto()
    IRON_FILINGS = auto()
    COPPER_FILINGS = auto()
    ALUMINUM_POWDER = auto()
    SULFUR_POWDER = auto()
    COAL_DUST = auto()
    CRUSHED_GLASS = auto()
    SNOW = auto()
    ICE_CRYSTALS = auto()
    RUST_POWDER = auto()
    SALT_WATER = auto()
    OIL = auto()
    GASOLINE = auto()
    ETHANOL = auto()
    MERCURY = auto()
    ACID = auto()
    BASE = auto()
    VINEGAR = auto()
    BRINE = auto()
    MUD = auto()
    SLURRY = auto()
    MILK = auto()
    HONEY = auto()
    RESIN = auto()
    MOLTEN_WAX = auto()
    LIQUID_NITROGEN = auto()
    LIQUID_OXYGEN = auto()
    LIQUID_HYDROGEN = auto()
    AMMONIA_SOLUTION = auto()
    BLEACH = auto()
    SOAP_WATER = auto()
    INK = auto()
    STEAM = auto()
    SMOKE = auto()
    OXYGEN = auto()
    HYDROGEN = auto()
    NITROGEN = auto()
    CARBON_DIOXIDE = auto()
    METHANE = auto()
    CHLORINE_GAS = auto()
    AMMONIA_GAS = auto()
    SULFUR_DIOXIDE = auto()
    HELIUM = auto()
    NEON = auto()
    RADON = auto()
    PROPANE = auto()
    NATURAL_GAS = auto()
    STONE = auto()
    GRANITE = auto()
    BASALT = auto()
    LIMESTONE = auto()
    MARBLE = auto()
    OBSIDIAN = auto()
    GLASS = auto()
    BRICK = auto()
    CONCRETE = auto()
    CERAMIC = auto()
    SLATE = auto()
    SHALE = auto()
    SANDSTONE = auto()
    ICE = auto()
    STEEL = auto()
    IRON = auto()
    COPPER = auto()
    ALUMINUM = auto()
    LEAD = auto()
    GOLD = auto()
    SILVER = auto()
    ZINC = auto()
    TIN = auto()
    NICKEL = auto()
    TITANIUM = auto()
    MAGNESIUM = auto()
    SODIUM = auto()
    POTASSIUM = auto()
    URANIUM = auto()
    GRASS = auto()
    WOOD = auto()
    PAPER = auto()
    PLASTIC = auto()
    RUBBER = auto()
    WAX = auto()
    PLANT_MATTER = auto()
    COMPOST = auto()
    SLEDGE_HAMMER = auto()
    GRENADE = auto()
    FIRE_EXTINGUISHER = auto()
    FIRE = auto()
    SPARK = auto()


POWDER = "powder"
LIQUID = "liquid"
GAS = "gas"
SOLID = "solid"
ENERGY = "energy"


@dataclass(frozen=True)
class ElementInfo:
    name: str
    hotkey: str
    density: int
    swatch: tuple[int, int, int]
    description: str
    category: str
    state: str
    spread: int = 0
    viscosity: float = 0.0
    initial_heat: int = 0
    flammable: int = 0
    soluble: bool = False
    corrosive: int = 0
    reactive: bool = False
    decay: int = 0
    brush_density: float = 0.78
    glow: tuple[int, int, int] | None = None
    decay_to: Element | None = None


@dataclass(frozen=True)
class CategoryInfo:
    name: str
    hint: str


def _m(
    name: str,
    hotkey: str,
    density: int,
    swatch: tuple[int, int, int],
    description: str,
    category: str,
    state: str,
    *,
    spread: int = 0,
    viscosity: float = 0.0,
    initial_heat: int = 0,
    flammable: int = 0,
    soluble: bool = False,
    corrosive: int = 0,
    reactive: bool = False,
    decay: int = 0,
    brush_density: float = 0.78,
    glow: tuple[int, int, int] | None = None,
    decay_to: Element | None = None,
) -> ElementInfo:
    return ElementInfo(
        name,
        hotkey,
        density,
        swatch,
        description,
        category,
        state,
        spread,
        viscosity,
        initial_heat,
        flammable,
        soluble,
        corrosive,
        reactive,
        decay,
        brush_density,
        glow,
        decay_to,
    )


ELEMENTS: dict[Element, ElementInfo] = {
    Element.SAND: _m("Sand", "1", 1600, (203, 170, 92), "Dry grains pile into stable slopes and sink through lighter liquids.", "Powders", POWDER),
    Element.WATER: _m("Water", "2", 1000, (56, 122, 172), "Liquid water flows quickly, wets soil, cools hot matter, and dissolves salts.", "Liquids", LIQUID, spread=8, viscosity=0.05, brush_density=0.9),
    Element.LAVA: _m("Lava", "3", 2800, (236, 89, 27), "Molten rock is dense, slow, hot, glowing, and quenches into volcanic glass.", "Heat", LIQUID, spread=3, viscosity=0.72, initial_heat=255, reactive=True, brush_density=0.82, glow=(255, 117, 28)),
    Element.DIRT: _m("Dirt", "4", 1400, (104, 78, 51), "Loose soil clumps, darkens when wet, and can turn into mud with water.", "Powders", POWDER),
    Element.GRAVEL: _m("Gravel", "", 1700, (118, 111, 96), "Coarse rock fragments fall steeply and settle into rough piles.", "Powders", POWDER, brush_density=0.7),
    Element.SILT: _m("Silt", "", 1280, (142, 128, 98), "Fine mineral sediment flows softly and muddies water.", "Powders", POWDER, brush_density=0.86),
    Element.CLAY: _m("Clay", "", 1600, (126, 93, 70), "Fine sticky mineral powder becomes heavy and cohesive when wet.", "Powders", POWDER, brush_density=0.82),
    Element.LOAM: _m("Loam", "", 1200, (92, 70, 46), "Balanced fertile soil holds water and packs into soft banks.", "Powders", POWDER),
    Element.PEAT: _m("Peat", "", 350, (61, 45, 31), "Light organic soil floats more easily and burns slowly when dry.", "Organics", POWDER, flammable=35, brush_density=0.72),
    Element.ASH: _m("Ash", "", 560, (124, 124, 116), "Very light combustion residue drifts into loose grey deposits.", "Powders", POWDER, brush_density=0.7),
    Element.CHARCOAL_DUST: _m("Charcoal Dust", "", 420, (37, 36, 34), "Carbon-rich dust is light, dark, and combustible.", "Reactive", POWDER, flammable=85, reactive=True, brush_density=0.72),
    Element.SAWDUST: _m("Sawdust", "", 210, (176, 126, 67), "Dry wood particles are very light and ignite easily.", "Organics", POWDER, flammable=95, brush_density=0.72),
    Element.FLOUR: _m("Flour", "", 590, (222, 212, 184), "Fine organic powder piles softly and is explosively flammable as dust.", "Reactive", POWDER, flammable=92, reactive=True, brush_density=0.84),
    Element.SALT: _m("Salt", "", 1200, (232, 229, 213), "Soluble crystals fall like sand and brine water on contact.", "Powders", POWDER, soluble=True),
    Element.SUGAR: _m("Sugar", "", 850, (229, 221, 198), "Soluble crystals caramelize or burn near strong heat.", "Powders", POWDER, soluble=True, flammable=35),
    Element.BAKING_SODA: _m("Baking Soda", "", 1000, (218, 223, 214), "Mild alkaline powder neutralizes acids and releases carbon dioxide.", "Reactive", POWDER, soluble=True, reactive=True),
    Element.CEMENT_POWDER: _m("Cement Powder", "", 1440, (145, 145, 135), "Hydraulic powder hydrates into hard concrete when mixed with water.", "Reactive", POWDER, reactive=True),
    Element.GYPSUM_POWDER: _m("Gypsum Powder", "", 960, (214, 207, 190), "Soft calcium sulfate powder forms pale mineral sediment.", "Powders", POWDER),
    Element.CHALK_DUST: _m("Chalk Dust", "", 700, (220, 217, 199), "Light carbonate powder reacts with acids and settles slowly.", "Reactive", POWDER, reactive=True),
    Element.TALC: _m("Talc", "", 850, (201, 207, 194), "Very soft mineral powder slides and settles in pale layers.", "Powders", POWDER),
    Element.IRON_FILINGS: _m("Iron Filings", "", 2500, (84, 86, 82), "Dense metal particles sink through most liquids and rust in corrosive fluids.", "Metals", POWDER, reactive=True, brush_density=0.72),
    Element.COPPER_FILINGS: _m("Copper Filings", "", 3200, (184, 103, 55), "Heavy copper particles sink fast and resist mild corrosion.", "Metals", POWDER, reactive=True, brush_density=0.72),
    Element.ALUMINUM_POWDER: _m("Aluminum Powder", "", 960, (190, 196, 194), "Light metal powder can burn hot when ignited.", "Reactive", POWDER, flammable=75, reactive=True, brush_density=0.72),
    Element.SULFUR_POWDER: _m("Sulfur Powder", "", 1200, (205, 183, 56), "Yellow reactive powder burns blue-orange and forms acidic gas.", "Reactive", POWDER, flammable=70, reactive=True),
    Element.COAL_DUST: _m("Coal Dust", "", 830, (30, 29, 27), "Carbon dust is dense enough to pile and readily combustible.", "Reactive", POWDER, flammable=88, reactive=True),
    Element.CRUSHED_GLASS: _m("Crushed Glass", "", 1500, (145, 178, 182), "Angular glass grains fall sharply and do not dissolve.", "Powders", POWDER, brush_density=0.68),
    Element.SNOW: _m("Snow", "", 120, (228, 238, 242), "Loose ice crystals are light and melt into water when warmed.", "Heat", POWDER, reactive=True, brush_density=0.9),
    Element.ICE_CRYSTALS: _m("Ice Crystals", "", 400, (192, 224, 239), "Granular frozen water sinks less than stone and melts under heat.", "Heat", POWDER, reactive=True, brush_density=0.76),
    Element.RUST_POWDER: _m("Rust Powder", "", 1300, (151, 71, 36), "Iron oxide powder forms from corrosion and settles like dry soil.", "Powders", POWDER),
    Element.SALT_WATER: _m("Salt Water", "", 1030, (46, 109, 159), "Slightly denser water carries dissolved salts and conducts reactions.", "Liquids", LIQUID, spread=7, viscosity=0.07, brush_density=0.9),
    Element.OIL: _m("Oil", "", 880, (56, 47, 25), "Viscous fuel floats on water and burns with smoke.", "Liquids", LIQUID, spread=5, viscosity=0.42, flammable=85, reactive=True),
    Element.GASOLINE: _m("Gasoline", "", 740, (180, 154, 75), "Volatile fuel spreads quickly, floats, and ignites violently.", "Reactive", LIQUID, spread=8, viscosity=0.12, flammable=100, reactive=True, brush_density=0.84),
    Element.ETHANOL: _m("Ethanol", "", 789, (166, 185, 166), "Alcohol flows easily, mixes with water, and burns cleanly.", "Liquids", LIQUID, spread=7, viscosity=0.12, flammable=90, reactive=True),
    Element.MERCURY: _m("Mercury", "", 13534, (164, 169, 167), "Extremely dense liquid metal beads and sinks through nearly everything fluid.", "Metals", LIQUID, spread=4, viscosity=0.28, brush_density=0.65),
    Element.ACID: _m("Acid", "", 1150, (125, 212, 62), "Corrosive liquid attacks carbonates, many metals, and organic matter.", "Reactive", LIQUID, spread=7, viscosity=0.1, corrosive=95, reactive=True, brush_density=0.86),
    Element.BASE: _m("Base", "", 1100, (98, 134, 224), "Alkaline solution neutralizes acids and dissolves some organics.", "Reactive", LIQUID, spread=7, viscosity=0.12, corrosive=40, reactive=True),
    Element.VINEGAR: _m("Vinegar", "", 1010, (178, 172, 118), "Weak acetic acid flows like water and reacts mildly with carbonates.", "Liquids", LIQUID, spread=7, viscosity=0.08, corrosive=20, reactive=True),
    Element.BRINE: _m("Brine", "", 1180, (39, 96, 143), "Concentrated salty water is heavy and settles below fresh water.", "Liquids", LIQUID, spread=6, viscosity=0.16, brush_density=0.9),
    Element.MUD: _m("Mud", "", 1700, (79, 61, 42), "Wet soil slurry is heavy, slow, and clumps into dark deposits.", "Liquids", LIQUID, spread=3, viscosity=0.78, brush_density=0.86),
    Element.SLURRY: _m("Slurry", "", 1450, (101, 96, 83), "Suspended mineral liquid flows slowly and settles in basins.", "Liquids", LIQUID, spread=4, viscosity=0.55, brush_density=0.86),
    Element.MILK: _m("Milk", "", 1030, (224, 222, 204), "Organic emulsion flows like water and can spoil or burn near heat.", "Liquids", LIQUID, spread=7, viscosity=0.14, flammable=15),
    Element.HONEY: _m("Honey", "", 1420, (203, 132, 32), "Very viscous sugar-rich liquid creeps slowly and caramelizes when hot.", "Liquids", LIQUID, spread=2, viscosity=0.92, flammable=25),
    Element.RESIN: _m("Resin", "", 1100, (168, 91, 35), "Sticky organic fluid flows very slowly and burns smoky.", "Organics", LIQUID, spread=2, viscosity=0.88, flammable=80, reactive=True),
    Element.MOLTEN_WAX: _m("Molten Wax", "", 820, (214, 189, 139), "Warm wax is buoyant, slow, and can burn.", "Organics", LIQUID, spread=3, viscosity=0.72, initial_heat=90, flammable=70),
    Element.LIQUID_NITROGEN: _m("Liquid Nitrogen", "", 808, (146, 207, 235), "Cryogenic liquid boils into nitrogen gas and freezes nearby water.", "Heat", LIQUID, spread=8, viscosity=0.08, reactive=True, decay=2, brush_density=0.86, decay_to=Element.NITROGEN),
    Element.LIQUID_OXYGEN: _m("Liquid Oxygen", "", 1141, (90, 152, 230), "Cryogenic oxidizer intensifies combustion and boils into oxygen.", "Reactive", LIQUID, spread=8, viscosity=0.1, reactive=True, decay=2, brush_density=0.86, decay_to=Element.OXYGEN),
    Element.LIQUID_HYDROGEN: _m("Liquid Hydrogen", "", 71, (190, 220, 237), "Ultra-light cryogenic fuel boils rapidly and ignites with oxygen.", "Reactive", LIQUID, spread=8, viscosity=0.06, flammable=100, reactive=True, decay=3, brush_density=0.82, decay_to=Element.HYDROGEN),
    Element.AMMONIA_SOLUTION: _m("Ammonia Solution", "", 900, (129, 180, 196), "Alkaline ammonia water reacts dangerously with bleach.", "Reactive", LIQUID, spread=7, viscosity=0.09, corrosive=25, reactive=True),
    Element.BLEACH: _m("Bleach", "", 1080, (211, 224, 154), "Oxidizing cleaner reacts with acids or ammonia to release harmful gas.", "Reactive", LIQUID, spread=7, viscosity=0.1, corrosive=45, reactive=True),
    Element.SOAP_WATER: _m("Soap Water", "", 1005, (105, 171, 190), "Slightly viscous surfactant water spreads and mixes with oils.", "Liquids", LIQUID, spread=7, viscosity=0.2),
    Element.INK: _m("Ink", "", 1050, (21, 28, 57), "Pigmented fluid spreads slowly and stains porous powders.", "Liquids", LIQUID, spread=6, viscosity=0.24),
    Element.STEAM: _m("Steam", "", 6, (182, 194, 194), "Hot water vapor rises, cools, and can condense back into water.", "Gases", GAS, spread=5, initial_heat=140, decay=1, brush_density=0.46, decay_to=Element.WATER),
    Element.SMOKE: _m("Smoke", "", 8, (75, 72, 67), "Sooty hot gas drifts upward and slowly disperses.", "Gases", GAS, spread=5, initial_heat=90, decay=1, brush_density=0.42),
    Element.OXYGEN: _m("Oxygen", "", 14, (130, 176, 230), "Oxidizing gas supports fire and makes fuels burn hotter.", "Gases", GAS, spread=5, reactive=True, brush_density=0.36),
    Element.HYDROGEN: _m("Hydrogen", "", 1, (182, 215, 232), "Extremely light flammable gas rises quickly and explodes with oxidizer.", "Reactive", GAS, spread=6, flammable=100, reactive=True, brush_density=0.34),
    Element.NITROGEN: _m("Nitrogen", "", 12, (112, 138, 166), "Mostly inert gas drifts and dilutes reactive atmospheres.", "Gases", GAS, spread=4, brush_density=0.34),
    Element.CARBON_DIOXIDE: _m("Carbon Dioxide", "", 18, (92, 101, 104), "Heavy gas sinks and can smother flames.", "Gases", GAS, spread=4, brush_density=0.34),
    Element.METHANE: _m("Methane", "", 7, (158, 178, 136), "Light flammable gas rises and burns with oxygen.", "Reactive", GAS, spread=6, flammable=95, reactive=True, brush_density=0.34),
    Element.CHLORINE_GAS: _m("Chlorine Gas", "", 32, (154, 176, 70), "Heavy corrosive gas sinks and attacks reactive materials.", "Reactive", GAS, spread=4, corrosive=80, reactive=True, brush_density=0.32),
    Element.AMMONIA_GAS: _m("Ammonia Gas", "", 7, (142, 191, 197), "Light alkaline gas rises and reacts with bleach or acids.", "Reactive", GAS, spread=5, corrosive=25, reactive=True, brush_density=0.32),
    Element.SULFUR_DIOXIDE: _m("Sulfur Dioxide", "", 26, (141, 132, 85), "Dense acidic gas forms from burning sulfur.", "Reactive", GAS, spread=4, corrosive=50, reactive=True, brush_density=0.32),
    Element.HELIUM: _m("Helium", "", 2, (190, 196, 218), "Very light inert gas rises rapidly.", "Gases", GAS, spread=7, brush_density=0.3),
    Element.NEON: _m("Neon", "", 9, (214, 114, 99), "Inert noble gas diffuses and glows only in energetic conditions.", "Gases", GAS, spread=5, brush_density=0.3),
    Element.RADON: _m("Radon", "", 98, (102, 96, 130), "Very heavy noble gas pools in low areas.", "Gases", GAS, spread=3, brush_density=0.3),
    Element.PROPANE: _m("Propane", "", 18, (170, 152, 101), "Dense flammable gas spreads low and ignites easily.", "Reactive", GAS, spread=5, flammable=95, reactive=True, brush_density=0.34),
    Element.NATURAL_GAS: _m("Natural Gas", "", 8, (149, 165, 111), "Light fuel gas rises and burns rapidly.", "Reactive", GAS, spread=6, flammable=95, reactive=True, brush_density=0.34),
    Element.STONE: _m("Stone", "", 2600, (111, 112, 106), "Generic hard rock is heavy, stable, and erosion-resistant.", "Stone", SOLID, brush_density=1.0),
    Element.GRANITE: _m("Granite", "", 2700, (137, 128, 121), "Dense crystalline rock forms immobile blocks.", "Stone", SOLID, brush_density=1.0),
    Element.BASALT: _m("Basalt", "", 3000, (58, 60, 59), "Dark volcanic rock forms from cooled lava.", "Stone", SOLID, brush_density=1.0),
    Element.LIMESTONE: _m("Limestone", "", 2550, (185, 180, 151), "Carbonate rock reacts with acid to release carbon dioxide.", "Reactive", SOLID, reactive=True, brush_density=1.0),
    Element.MARBLE: _m("Marble", "", 2700, (213, 208, 194), "Dense carbonate stone reacts slowly with acid.", "Reactive", SOLID, reactive=True, brush_density=1.0),
    Element.OBSIDIAN: _m("Obsidian", "", 2400, (24, 24, 31), "Volcanic glass forms when lava quenches rapidly.", "Stone", SOLID, brush_density=1.0),
    Element.GLASS: _m("Glass", "", 2500, (145, 197, 205), "Brittle amorphous solid is inert and transparent blue-green.", "Stone", SOLID, brush_density=1.0),
    Element.BRICK: _m("Brick", "", 1900, (139, 67, 43), "Fired clay block is porous, hard, and heat tolerant.", "Stone", SOLID, brush_density=1.0),
    Element.CONCRETE: _m("Concrete", "", 2400, (127, 128, 120), "Hydrated cement cures into a dense immobile solid.", "Stone", SOLID, brush_density=1.0),
    Element.CERAMIC: _m("Ceramic", "", 2300, (190, 174, 146), "Fired mineral solid resists heat and corrosion.", "Stone", SOLID, brush_density=1.0),
    Element.SLATE: _m("Slate", "", 2800, (75, 83, 86), "Layered metamorphic stone is dense and stable.", "Stone", SOLID, brush_density=1.0),
    Element.SHALE: _m("Shale", "", 2500, (78, 71, 63), "Fine layered sedimentary rock can break into dusty fragments.", "Stone", SOLID, brush_density=1.0),
    Element.SANDSTONE: _m("Sandstone", "", 2300, (177, 140, 82), "Porous sand-cemented rock is lighter than granite.", "Stone", SOLID, brush_density=1.0),
    Element.ICE: _m("Ice", "", 917, (173, 216, 235), "Solid frozen water floats on water and melts when heated.", "Heat", SOLID, reactive=True, brush_density=1.0),
    Element.STEEL: _m("Steel", "", 7850, (116, 122, 122), "Dense iron alloy is strong, heavy, and heat conductive.", "Metals", SOLID, reactive=True, brush_density=1.0),
    Element.IRON: _m("Iron", "", 7870, (94, 92, 85), "Dense metal rusts in corrosive or wet oxidizing conditions.", "Metals", SOLID, reactive=True, brush_density=1.0),
    Element.COPPER: _m("Copper", "", 8960, (184, 97, 48), "Heavy conductive metal resists water but reacts with strong acid.", "Metals", SOLID, reactive=True, brush_density=1.0),
    Element.ALUMINUM: _m("Aluminum", "", 2700, (181, 190, 190), "Light metal forms oxide and can burn as powder.", "Metals", SOLID, reactive=True, brush_density=1.0),
    Element.LEAD: _m("Lead", "", 11340, (75, 80, 86), "Very dense soft metal sinks through almost every liquid.", "Metals", SOLID, reactive=True, brush_density=1.0),
    Element.GOLD: _m("Gold", "", 19300, (215, 166, 53), "Extremely dense noble metal is chemically resistant.", "Metals", SOLID, brush_density=1.0),
    Element.SILVER: _m("Silver", "", 10490, (199, 202, 198), "Dense bright metal is conductive and mildly reactive.", "Metals", SOLID, reactive=True, brush_density=1.0),
    Element.ZINC: _m("Zinc", "", 7140, (139, 146, 142), "Bluish metal reacts with acids to release hydrogen.", "Metals", SOLID, reactive=True, brush_density=1.0),
    Element.TIN: _m("Tin", "", 7310, (166, 170, 166), "Soft metal is dense and corrosion-resistant.", "Metals", SOLID, reactive=True, brush_density=1.0),
    Element.NICKEL: _m("Nickel", "", 8900, (133, 139, 132), "Dense corrosion-resistant metal.", "Metals", SOLID, reactive=True, brush_density=1.0),
    Element.TITANIUM: _m("Titanium", "", 4500, (145, 151, 151), "Strong light metal resists corrosion and heat.", "Metals", SOLID, reactive=True, brush_density=1.0),
    Element.MAGNESIUM: _m("Magnesium", "", 1740, (183, 187, 174), "Light reactive metal burns bright white when ignited.", "Reactive", SOLID, flammable=80, reactive=True, brush_density=1.0),
    Element.SODIUM: _m("Sodium", "", 970, (176, 178, 156), "Soft reactive metal floats and reacts violently with water.", "Reactive", SOLID, reactive=True, brush_density=1.0),
    Element.POTASSIUM: _m("Potassium", "", 860, (168, 160, 142), "Very reactive light metal ignites around water.", "Reactive", SOLID, reactive=True, brush_density=1.0),
    Element.URANIUM: _m("Uranium", "", 19050, (75, 105, 73), "Extremely dense radioactive metal behaves as a heavy solid here.", "Metals", SOLID, reactive=True, brush_density=1.0),
    Element.GRASS: _m("Grass", "", 520, (58, 147, 52), "Living turf forms a walkable green surface over soil and can burn when heated.", "Organics", SOLID, flammable=48, reactive=True, brush_density=1.0),
    Element.WOOD: _m("Wood", "", 700, (121, 78, 43), "Dry organic solid floats, chars, and burns into ash and smoke.", "Organics", SOLID, flammable=80, reactive=True, brush_density=1.0),
    Element.PAPER: _m("Paper", "", 800, (218, 210, 181), "Thin dry cellulose ignites quickly and leaves ash.", "Organics", SOLID, flammable=100, reactive=True, brush_density=1.0),
    Element.PLASTIC: _m("Plastic", "", 950, (54, 92, 132), "Synthetic organic solid melts and burns smoky.", "Organics", SOLID, flammable=70, reactive=True, brush_density=1.0),
    Element.RUBBER: _m("Rubber", "", 1100, (24, 24, 22), "Elastic hydrocarbon solid burns with thick smoke.", "Organics", SOLID, flammable=85, reactive=True, brush_density=1.0),
    Element.WAX: _m("Wax", "", 900, (218, 197, 151), "Solid hydrocarbon melts to liquid wax and burns.", "Organics", SOLID, flammable=80, reactive=True, brush_density=1.0),
    Element.PLANT_MATTER: _m("Plant Matter", "", 500, (65, 116, 48), "Moist organic material dries, floats, composts, and burns.", "Organics", SOLID, flammable=55, reactive=True, brush_density=1.0),
    Element.COMPOST: _m("Compost", "", 700, (69, 52, 35), "Decayed organic matter holds water and burns poorly.", "Organics", POWDER, flammable=25, brush_density=0.78),
    Element.SLEDGE_HAMMER: _m("Sledge Hammer", "", 5200, (78, 84, 84), "Heavy steel head on a long handle. Equip it in the player's hand, then hold and drag to swing.", "Weapons", SOLID, brush_density=0.0),
    Element.GRENADE: _m("Grenade", "", 6400, (68, 92, 61), "Heavy fragmentation grenade. Hold both mouse buttons, then release right mouse to throw.", "Weapons", SOLID, brush_density=0.0),
    Element.FIRE_EXTINGUISHER: _m("Fire Extinguisher", "7", 3500, (190, 31, 35), "Handheld CO2 extinguisher. Hold F or left mouse to spray from the player's hand and smother flames.", "Weapons", SOLID, brush_density=0.0),
    Element.FIRE: _m("Fire", "", 2, (244, 104, 35), "Hot reactive plasma-like flame rises, consumes fuels, and emits smoke.", "Heat", ENERGY, spread=4, initial_heat=255, reactive=True, decay=6, brush_density=0.32, glow=(255, 130, 44), decay_to=Element.SMOKE),
    Element.SPARK: _m("Spark", "", 1, (255, 218, 94), "Short-lived hot particle jumps through air and ignites volatile materials.", "Heat", ENERGY, spread=6, initial_heat=255, reactive=True, decay=22, brush_density=0.18, glow=(255, 220, 120)),
}


SPAWNABLE_ELEMENTS: tuple[Element, ...] = tuple(ELEMENTS.keys())
CATEGORY_INFOS: tuple[CategoryInfo, ...] = (
    CategoryInfo("All", "Every spawnable material"),
    CategoryInfo("Powders", "Granular and falling particles"),
    CategoryInfo("Liquids", "Flowing liquids and mixtures"),
    CategoryInfo("Gases", "Rising, sinking, and drifting gases"),
    CategoryInfo("Stone", "Rock, glass, ceramic, and concrete"),
    CategoryInfo("Metals", "Dense conductive solids and metal particles"),
    CategoryInfo("Organics", "Carbon-rich fuels and biological matter"),
    CategoryInfo("Reactive", "Corrosive, explosive, soluble, or oxidizing materials"),
    CategoryInfo("Heat", "Hot, cold, glowing, or phase-change materials"),
    CategoryInfo("Weapons", "Tools that damage and interact with the world"),
)


def elements_for_category(category: str) -> tuple[Element, ...]:
    if category == "All":
        return SPAWNABLE_ELEMENTS
    if category == "Reactive":
        return tuple(
            element
            for element, info in ELEMENTS.items()
            if info.reactive or info.flammable > 0 or info.corrosive > 0 or info.soluble
        )
    if category == "Heat":
        return tuple(
            element
            for element, info in ELEMENTS.items()
            if info.category == "Heat" or info.initial_heat >= 80 or info.glow is not None
        )
    return tuple(element for element, info in ELEMENTS.items() if info.category == category)


POWDERS = {element for element, info in ELEMENTS.items() if info.state == POWDER}
LIQUIDS = {element for element, info in ELEMENTS.items() if info.state == LIQUID}
GASES = {element for element, info in ELEMENTS.items() if info.state == GAS}
SOLIDS = {element for element, info in ELEMENTS.items() if info.state == SOLID}
ENERGY_ELEMENTS = {element for element, info in ELEMENTS.items() if info.state == ENERGY}
FLAMMABLES = {element for element, info in ELEMENTS.items() if info.flammable > 0}
CORROSIVES = {element for element, info in ELEMENTS.items() if info.corrosive > 0}
WATER_LIKE = {Element.WATER, Element.SALT_WATER, Element.BRINE, Element.SOAP_WATER}
CARBONATES = {Element.LIMESTONE, Element.MARBLE, Element.CHALK_DUST, Element.BAKING_SODA}
METALS = {
    Element.STEEL,
    Element.IRON,
    Element.COPPER,
    Element.ALUMINUM,
    Element.LEAD,
    Element.GOLD,
    Element.SILVER,
    Element.ZINC,
    Element.TIN,
    Element.NICKEL,
    Element.TITANIUM,
    Element.MAGNESIUM,
    Element.SODIUM,
    Element.POTASSIUM,
    Element.URANIUM,
    Element.IRON_FILINGS,
    Element.COPPER_FILINGS,
    Element.ALUMINUM_POWDER,
}

SAND_PALETTE = (
    (166, 137, 76),
    (185, 153, 83),
    (202, 173, 102),
    (222, 194, 122),
    (139, 113, 64),
    (214, 180, 89),
    (194, 160, 74),
)
WATER_PALETTE = (
    (24, 71, 105),
    (34, 98, 142),
    (55, 125, 171),
    (67, 149, 191),
    (20, 61, 94),
    (74, 162, 201),
)
LAVA_PALETTE = (
    (83, 27, 19),
    (135, 40, 20),
    (208, 65, 22),
    (246, 105, 25),
    (255, 163, 47),
    (255, 210, 85),
    (94, 38, 30),
)
FIRE_PALETTE = (
    (255, 245, 172),
    (255, 213, 96),
    (255, 159, 51),
    (234, 86, 31),
    (148, 45, 28),
    (83, 35, 27),
)
SPARK_PALETTE = (
    (255, 248, 189),
    (255, 225, 102),
    (255, 167, 52),
    (255, 109, 40),
)
SMOKE_PALETTE = (
    (48, 47, 45),
    (61, 59, 55),
    (78, 75, 69),
    (93, 88, 80),
    (41, 40, 39),
)
DIRT_PALETTE = (
    (62, 45, 31),
    (83, 61, 40),
    (101, 75, 48),
    (121, 90, 55),
    (70, 53, 37),
    (137, 105, 68),
    (52, 39, 31),
)
GRASS_PALETTE = (
    (31, 97, 39),
    (43, 126, 45),
    (58, 147, 52),
    (80, 170, 61),
    (39, 112, 36),
    (96, 186, 75),
    (26, 82, 34),
)


def color_for(
    element: int | Element,
    variant: int,
    moisture: int = 0,
    heat: int = 0,
    tick: int = 0,
) -> tuple[int, int, int]:
    kind = element if isinstance(element, Element) else Element(element)
    if kind == Element.SAND:
        base = SAND_PALETTE[variant % len(SAND_PALETTE)]
        shimmer = ((variant * 13 + tick // 20) % 5) - 2
        return _shift(base, shimmer, shimmer, shimmer // 2)
    if kind in (Element.WATER, Element.SALT_WATER, Element.BRINE, Element.SOAP_WATER):
        phase = (variant + tick // 6) % len(WATER_PALETTE)
        base = WATER_PALETTE[phase]
        if kind == Element.SALT_WATER:
            base = _mix(base, (38, 105, 145), 0.5)
        elif kind == Element.BRINE:
            base = _mix(base, (25, 77, 121), 0.6)
        sparkle = 14 if (variant + tick) % 37 == 0 else 0
        return _shift(base, sparkle // 2, sparkle, sparkle)
    if kind == Element.LAVA:
        flicker = (variant * 7 + tick // 2) % len(LAVA_PALETTE)
        base = LAVA_PALETTE[flicker]
        heat_boost = max(0, heat - 170) // 12
        return _shift(base, heat_boost * 2, heat_boost, 0)
    if kind == Element.FIRE:
        flicker = (variant * 11 + tick // 2) % len(FIRE_PALETTE)
        base = FIRE_PALETTE[flicker]
        cool = min(70, max(0, 255 - heat) // 3)
        if (variant + tick) % 19 == 0:
            base = FIRE_PALETTE[0]
        return (max(58, base[0] - cool), max(22, base[1] - cool), max(12, base[2] - cool // 2))
    if kind == Element.SPARK:
        flicker = (variant * 5 + tick) % len(SPARK_PALETTE)
        return SPARK_PALETTE[flicker]
    if kind == Element.SMOKE:
        phase = (variant * 3 + tick // 5) % len(SMOKE_PALETTE)
        base = SMOKE_PALETTE[phase]
        ember = min(32, heat // 8)
        return _shift(base, ember, ember // 2, 0)
    if kind in (Element.DIRT, Element.MUD, Element.LOAM, Element.COMPOST):
        base = DIRT_PALETTE[variant % len(DIRT_PALETTE)]
        if kind == Element.MUD:
            base = _mix(base, (56, 43, 32), 0.65)
        wet = min(95, moisture // 3)
        return (max(24, base[0] - wet), max(22, base[1] - wet), max(20, base[2] - wet // 2))
    if kind == Element.GRASS:
        base = GRASS_PALETTE[variant % len(GRASS_PALETTE)]
        blade = ((variant * 19 + tick // 8) % 9) - 4
        wet = min(55, moisture // 5)
        return (max(18, base[0] + blade - wet), max(42, base[1] + blade * 2 - wet), max(18, base[2] + blade - wet // 2))

    info = ELEMENTS[kind]
    base = info.swatch
    jitter = ((variant * 31 + tick // 9) % 17) - 8
    if info.state == LIQUID:
        jitter = ((variant * 17 + tick // 5) % 13) - 6
    elif info.state == GAS:
        jitter = ((variant * 7 + tick // 3) % 11) - 5
    color = _shift(base, jitter, jitter, jitter)

    if moisture and info.state in (POWDER, SOLID):
        wet = min(75, moisture // 4)
        color = (max(18, color[0] - wet), max(18, color[1] - wet), max(18, color[2] - wet))
    if heat > 80:
        glow = min(95, (heat - 80) // 2)
        color = _shift(color, glow, glow // 3, 0)
    if info.state == ENERGY:
        pulse = (variant + tick) % 50
        color = _shift(color, 40 if pulse < 25 else 10, 18 if pulse < 25 else 0, 0)
    return color


def _shift(color: tuple[int, int, int], r: int, g: int, b: int) -> tuple[int, int, int]:
    return (max(0, min(255, color[0] + r)), max(0, min(255, color[1] + g)), max(0, min(255, color[2] + b)))


def _mix(color_a: tuple[int, int, int], color_b: tuple[int, int, int], amount: float) -> tuple[int, int, int]:
    keep = 1.0 - amount
    return (
        round(color_a[0] * keep + color_b[0] * amount),
        round(color_a[1] * keep + color_b[1] * amount),
        round(color_a[2] * keep + color_b[2] * amount),
    )
