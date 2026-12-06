"""
PlantPal v1 — Plant Information Library
Save as plant_library.py and place beside main.py.

Usage:
    from plant_library import PLANTS, get_plant, list_plants

IMPORTANT:
- VWC = volumetric water content (% volume of water / volume of substrate).
- Research reference values are NOT calibrated ESP32 sensor thresholds.
- Studies differ in cultivar, pot, substrate and growing conditions.
- None means no defensible numerical value has been assigned.
- Calibrate the sensor in the actual growing medium and test pump delivery
  before enabling automatic watering.
"""

from copy import deepcopy

PLANTS = {
    "basil": {
        "id": "basil",
        "common_name": "Sweet Basil",
        "scientific_name": "Ocimum basilicum",
        "category": "Culinary herb",
        "description": "A fragrant culinary herb grown for its aromatic leaves. Basil prefers warmth, good light and a consistently moist but well-drained growing medium.",
        "sunlight": "Bright light; ideally around 6 hours or more of sun daily.",
        "watering_guidance": "Keep the growing medium evenly moist, but never leave the roots standing in water. Check moisture before watering.",
        "temperature_humidity": "Prefers warm conditions; protect from cold temperatures and drafts.",
        "care_tips": [
            "Pinch growing tips to encourage bushier growth.",
            "Harvest leaves regularly without removing too much foliage at once.",
            "Remove flower spikes if the goal is continued leafy growth.",
            "Use a pot with drainage holes."
        ],
        "research_reference_vwc_pct": 30,
        "research_reference_label": "30% VWC was one of the controlled treatment levels, not a universal optimum.",
        "research_reference": {
            "authors": "Currey, C. J., Flax, N. J., Litvin, A. G., & Metz, V. C.",
            "year": 2019,
            "title": "Substrate Volumetric Water Content Controls Growth and Development of Containerized Culinary Herbs",
            "journal": "Agronomy, 9(11), 667",
            "doi": "10.3390/agronomy9110667",
            "url": "https://doi.org/10.3390/agronomy9110667",
            "conditions": "Basil in 11.4 cm pots with 75% sphagnum peat and 25% coarse perlite; tested VWC levels included 15%, 23%, 30%, 38% and 45%.",
            "interpretation": "Growth and development increased as VWC increased across the tested range. 30% is a selected experimental reference, not the optimum."
        },
        "image_search_terms": "Ocimum basilicum sweet basil potted herb plant"
    },

    "parsley": {
        "id": "parsley",
        "common_name": "Parsley",
        "scientific_name": "Petroselinum crispum",
        "category": "Culinary herb",
        "description": "A leafy culinary herb available in flat-leaf and curly-leaf forms. It prefers a reasonably fertile medium with steady moisture and good drainage.",
        "sunlight": "Full sun to partial shade; protect from extreme afternoon heat.",
        "watering_guidance": "Water consistently and avoid allowing the root zone to dry completely. Ensure excess water can drain away.",
        "temperature_humidity": "Prefers mild growing conditions; prolonged high heat can reduce quality.",
        "care_tips": [
            "Harvest outer stems first to encourage continued growth.",
            "Use a sufficiently deep container for root development.",
            "Avoid waterlogging even though the plant prefers steady moisture.",
            "Remove yellowing or damaged leaves."
        ],
        "research_reference_vwc_pct": 38,
        "research_reference_label": "38% VWC was a tested treatment; the study did not establish a universal household irrigation trigger.",
        "research_reference": {
            "authors": "Currey, C. J., Flax, N. J., Litvin, A. G., & Metz, V. C.",
            "year": 2019,
            "title": "Substrate Volumetric Water Content Controls Growth and Development of Containerized Culinary Herbs",
            "journal": "Agronomy, 9(11), 667",
            "doi": "10.3390/agronomy9110667",
            "url": "https://doi.org/10.3390/agronomy9110667",
            "conditions": "Parsley in 11.4 cm pots with 75% sphagnum peat and 25% coarse perlite; tested VWC levels included 15%, 23%, 30%, 38% and 45%.",
            "interpretation": "Plant height and width increased with VWC up to around 38%; plants at 45% were not uniformly better on every growth measure. 38% is a selected experimental reference."
        },
        "image_search_terms": "Petroselinum crispum parsley plant in pot"
    },

    "sage": {
        "id": "sage",
        "common_name": "Common Sage",
        "scientific_name": "Salvia officinalis",
        "category": "Culinary herb",
        "description": "A woody perennial culinary herb with aromatic grey-green leaves. It generally prefers bright light and a freely draining medium.",
        "sunlight": "Full sun or the brightest available position.",
        "watering_guidance": "Allow the upper part of the growing medium to dry somewhat between waterings; avoid persistently wet roots.",
        "temperature_humidity": "Prefers warm, sunny and well-ventilated conditions.",
        "care_tips": [
            "Use a pot with drainage holes and a free-draining mix.",
            "Prune lightly to maintain a compact shape.",
            "Avoid frequent watering when the medium is still wet.",
            "Provide strong light to reduce weak, stretched growth."
        ],
        "research_reference_vwc_pct": 30,
        "research_reference_label": "30% VWC was an experimental treatment level, not a published universal optimum.",
        "research_reference": {
            "authors": "Currey, C. J., Flax, N. J., Litvin, A. G., & Metz, V. C.",
            "year": 2019,
            "title": "Substrate Volumetric Water Content Controls Growth and Development of Containerized Culinary Herbs",
            "journal": "Agronomy, 9(11), 667",
            "doi": "10.3390/agronomy9110667",
            "url": "https://doi.org/10.3390/agronomy9110667",
            "conditions": "Sage in 11.4 cm pots with 75% sphagnum peat and 25% coarse perlite; tested VWC levels included 15%, 23%, 30%, 38% and 45%.",
            "interpretation": "Growth and development were affected by substrate VWC. 30% is a selected treatment level for reference, not a proven household optimum."
        },
        "image_search_terms": "Salvia officinalis common sage potted herb"
    },

    "petunia": {
        "id": "petunia",
        "common_name": "Petunia",
        "scientific_name": "Petunia × hybrida",
        "category": "Flowering ornamental",
        "description": "A popular flowering ornamental available in many colours. Petunias produce abundant blooms when provided with adequate light, nutrition and regular moisture.",
        "sunlight": "Full sun is preferred for abundant flowering.",
        "watering_guidance": "Water when the growing medium begins to dry; keep moisture reasonably even during hot weather, while ensuring drainage.",
        "temperature_humidity": "Grows best in mild-to-warm conditions with good airflow.",
        "care_tips": [
            "Remove faded flowers to encourage continued blooming.",
            "Avoid keeping the pot constantly waterlogged.",
            "Provide adequate sunlight for flowering.",
            "Check containers more frequently in hot or windy weather."
        ],
        "research_reference_vwc_pct": 25,
        "research_reference_label": "Around 25% VWC was where the study found relatively little additional increase in shoot dry weight above that point.",
        "research_reference": {
            "authors": "Van Iersel, M. W., Dove, S., Kang, J.-G., & Burnett, S. E.",
            "year": 2010,
            "title": "Growth and Water Use of Petunia as Affected by Substrate Water Content and Daily Light Integral",
            "journal": "HortScience, 45(2), 277–282",
            "doi": "10.21273/HORTSCI.45.2.277",
            "url": "https://doi.org/10.21273/HORTSCI.45.2.277",
            "conditions": "Sensor-controlled irrigation maintained substrate VWC thresholds from 5% to 40% in container-grown petunias.",
            "interpretation": "Shoot dry weight increased as the threshold rose from 5% to approximately 25% VWC; increases above 25% were smaller. This is a production-study result, not a universal optimum."
        },
        "image_search_terms": "Petunia hybrida flowering petunia plant pot"
    },

    "rose": {
        "id": "rose",
        "common_name": "Landscape Rose",
        "scientific_name": "Rosa hybrida",
        "category": "Flowering ornamental",
        "description": "A flowering shrub valued for its blooms and fragrance. Container roses need adequate sunlight, airflow, nutrition and careful watering.",
        "sunlight": "At least 6 hours of direct sunlight is a useful general target.",
        "watering_guidance": "Water deeply when needed and allow excess water to drain. Avoid repeatedly wetting foliage and avoid waterlogged roots.",
        "temperature_humidity": "Needs good airflow; heat and humidity can increase disease pressure.",
        "care_tips": [
            "Prune dead, damaged and crossing stems.",
            "Water near the soil rather than routinely wetting the leaves.",
            "Remove fallen leaves to reduce disease risk.",
            "Use a container large enough for the chosen rose variety."
        ],
        "research_reference_vwc_pct": 30,
        "research_reference_label": "30% substrate moisture was a tested treatment; the study found similar growth and physiological responses at 30% and 40%.",
        "research_reference": {
            "authors": "Cai, X., Starman, T., Niu, G., & Hall, C.",
            "year": 2014,
            "title": "The Effect of Substrate Moisture Content on Growth and Physiological Responses of Two Landscape Roses",
            "journal": "HortScience, 49(6), 741–745",
            "doi": "10.21273/HORTSCI.49.6.741",
            "url": "https://doi.org/10.21273/HORTSCI.49.6.741",
            "conditions": "Two landscape rose cultivars were grown at constant substrate moisture contents of 10%, 20%, 30% and 40%.",
            "interpretation": "The study reported no differences in growth and physiological responses between 30% and 40% for the tested cultivars. 30% is a study-derived reference, not a universal optimum."
        },
        "image_search_terms": "Rosa hybrida potted rose flowering plant"
    },

    "gardenia": {
        "id": "gardenia",
        "common_name": "Gardenia",
        "scientific_name": "Gardenia jasminoides",
        "category": "Flowering evergreen ornamental",
        "description": "An evergreen ornamental shrub with glossy leaves and fragrant white flowers. Gardenias are sensitive to growing conditions and are commonly grown in acidic, well-drained media.",
        "sunlight": "Bright light with gentle morning sun; protect from harsh afternoon heat.",
        "watering_guidance": "Keep the root zone evenly moist but not saturated. Do not allow the pot to stand in drainage water.",
        "temperature_humidity": "Prefers warm conditions and relatively humid air; avoid sudden temperature changes.",
        "care_tips": [
            "Use an acidic growing medium formulated for acid-loving plants.",
            "Maintain even moisture rather than alternating between drought and saturation.",
            "Provide good drainage and avoid standing water.",
            "Watch for yellow leaves, which can have several causes including nutrient issues."
        ],
        "research_reference_vwc_pct": None,
        "research_reference_label": "No numerical value assigned: a Gardenia-specific study set-point and conditions must be verified before adding a number.",
        "research_reference": {
            "authors": None,
            "year": None,
            "title": None,
            "journal": None,
            "doi": None,
            "url": None,
            "conditions": "A Gardenia-specific numerical VWC threshold requires verification from the original research paper.",
            "interpretation": "Do not use a guessed VWC value as a research result or automatic irrigation trigger."
        },
        "image_search_terms": "Gardenia jasminoides white fragrant flowers potted plant"
    },

    "hibiscus": {
        "id": "hibiscus",
        "common_name": "Chinese Hibiscus",
        "scientific_name": "Hibiscus rosa-sinensis",
        "category": "Flowering ornamental",
        "description": "A tropical flowering shrub with large, colourful blooms. It benefits from bright light, warmth and regular moisture during active growth.",
        "sunlight": "Bright light; several hours of direct sun support flowering.",
        "watering_guidance": "Water thoroughly when the upper growing medium begins to dry. Avoid prolonged saturation.",
        "temperature_humidity": "Prefers warm conditions and does not tolerate cold drafts well.",
        "care_tips": [
            "Provide strong light for good flowering.",
            "Prune to encourage branching and maintain shape.",
            "Use a well-drained potting medium.",
            "Monitor moisture more frequently during hot weather and active growth."
        ],
        "research_reference_vwc_pct": 30,
        "research_reference_label": "30% VWC was a tested irrigation set-point and was reported as a water-saving treatment without a biomass or quality penalty in the study.",
        "research_reference": {
            "authors": "Fulcher, A. F., Buxton, J. W., & Geneve, R. L.",
            "year": 2012,
            "title": "Developing a physiological-based, on-demand irrigation system for container production",
            "journal": "Scientia Horticulturae, 138, 221–226",
            "doi": "10.1016/j.scienta.2012.02.030",
            "url": "https://doi.org/10.1016/j.scienta.2012.02.030",
            "conditions": "The study used Hibiscus rosa-sinensis 'Cashmere Wind' and tested irrigation set-points of 49%, 41%, 30% and 22% VWC.",
            "interpretation": "The 30% set-point reduced water use by 27% compared with the wettest treatment, with no biomass or quality penalty reported. This is cultivar- and system-specific."
        },
        "image_search_terms": "Hibiscus rosa sinensis Chinese hibiscus flowering pot"
    },

    "poinsettia": {
        "id": "poinsettia",
        "common_name": "Poinsettia",
        "scientific_name": "Euphorbia pulcherrima",
        "category": "Indoor ornamental",
        "description": "A popular ornamental plant known for colourful red, pink or cream bracts. It needs careful watering indoors because persistently wet roots can cause problems.",
        "sunlight": "Bright, indirect natural light.",
        "watering_guidance": "Water when the upper part of the growing medium begins to dry, then allow excess water to drain completely.",
        "temperature_humidity": "Prefers stable, warm indoor conditions; protect from cold drafts.",
        "care_tips": [
            "Remove decorative foil or ensure it does not trap drainage water.",
            "Keep away from cold drafts and sudden temperature changes.",
            "Do not leave the pot sitting in a saucer of water.",
            "Check the medium before watering rather than following a fixed calendar."
        ],
        "research_reference_vwc_pct": 20,
        "research_reference_label": "A 2026 indoor study found constant 20% VWC maintained ornamental quality under its study conditions.",
        "research_reference": {
            "authors": None,
            "year": 2026,
            "title": "Low and constant substrate moisture maintains quality and improves water use efficiency in indoor poinsettia",
            "journal": "Scientia Horticulturae, 361, 114856",
            "doi": "10.1016/j.scienta.2026.114856",
            "url": "https://doi.org/10.1016/j.scienta.2026.114856",
            "conditions": "Indoor post-production poinsettia 'Prestige Red' was studied for six weeks with constant VWC at 20% or 50%, and fluctuating irrigation triggered below those levels.",
            "interpretation": "Constant 20% VWC maintained ornamental quality and achieved the highest water-use efficiency among the tested treatments. Specific to the cultivar and indoor conditions."
        },
        "image_search_terms": "Euphorbia pulcherrima poinsettia red bracts potted plant"
    },

    "tomato": {
        "id": "tomato",
        "common_name": "Tomato",
        "scientific_name": "Solanum lycopersicum",
        "category": "Edible fruiting plant",
        "description": "A fruiting plant that can be grown in containers with adequate sunlight, a sufficiently large pot, regular feeding and support.",
        "sunlight": "Full sun; aim for around 6–8 hours of direct light.",
        "watering_guidance": "Maintain reasonably even moisture, especially during flowering and fruit development. Avoid repeated severe drying and saturation.",
        "temperature_humidity": "Warm growing conditions with good airflow; extreme heat can interfere with flowering and fruit set.",
        "care_tips": [
            "Use a large container with drainage holes.",
            "Provide a stake or cage for support.",
            "Water consistently to reduce moisture fluctuations.",
            "Avoid wetting foliage unnecessarily and inspect regularly for pests."
        ],
        "research_reference_vwc_pct": 20,
        "research_reference_label": "20% VWC was the well-watered comparison treatment in a tomato disease-risk experiment, not a universal optimum.",
        "research_reference": {
            "authors": "Del Castillo Múnera, J., Belayneh, B., Lea-Cox, J., & Swett, C. L.",
            "year": 2019,
            "title": "Effects of Set-Point Substrate Moisture Control on Oomycete Disease Risk in Containerized Annual Crops Based on the Tomato–Phytophthora capsici Pathosystem",
            "journal": "Phytopathology, 109(8)",
            "doi": "10.1094/PHYTO-03-18-0096-R",
            "url": "https://doi.org/10.1094/PHYTO-03-18-0096-R",
            "conditions": "The containerized tomato pathosystem compared 10% and 15% VWC with a well-watered 20% VWC treatment.",
            "interpretation": "20% is the well-watered comparison condition in this disease-risk study, not a general growth optimum or household trigger."
        },
        "image_search_terms": "Solanum lycopersicum cherry tomato plant growing in pot"
    },

    "cactus": {
        "id": "cactus",
        "common_name": "Household Cactus",
        "scientific_name": "Cactaceae (species not specified)",
        "category": "Succulent ornamental",
        "description": "A broad household category for small ornamental cacti. Cacti store water in their tissues and generally need a very free-draining growing medium with substantial drying between waterings. Requirements vary widely by species.",
        "sunlight": "Usually bright light; direct-sun tolerance and ideal exposure depend on species and previous growing conditions.",
        "watering_guidance": "Do not keep the growing medium continuously moist. Water thoroughly only when the appropriate cactus mix has dried substantially, and allow all excess water to drain.",
        "temperature_humidity": "Species-dependent; many common desert cacti prefer warm, bright conditions and good airflow.",
        "care_tips": [
            "Use a gritty, fast-draining cactus and succulent mix.",
            "Choose a pot with drainage holes.",
            "Do not water on a fixed daily schedule.",
            "Reduce watering during cool or dormant periods, depending on species."
        ],
        "research_reference_vwc_pct": None,
        "research_reference_label": "No numerical household-cactus VWC value assigned. Research on other cactus species, field soils or production systems cannot safely be transferred to an unspecified potted household cactus.",
        "research_reference": {
            "authors": None,
            "year": None,
            "title": None,
            "journal": None,
            "doi": None,
            "url": None,
            "conditions": "A species-specific study in the actual cactus potting mix is required before assigning a quantitative VWC threshold.",
            "interpretation": "Keep the numerical research value unset. Do not substitute a forage cactus or prickly-pear field-soil value for a generic indoor cactus."
        },
        "image_search_terms": "small common indoor cactus in terracotta pot"
    },
}


def list_plants():
    """Return plant IDs, names and categories for a selection menu."""
    return [
        {
            "id": plant_id,
            "common_name": plant["common_name"],
            "scientific_name": plant["scientific_name"],
            "category": plant["category"],
        }
        for plant_id, plant in PLANTS.items()
    ]


def get_plant(plant_id):
    """Return a copy of a plant entry, or None if the ID is unknown."""
    plant = PLANTS.get(plant_id)
    return deepcopy(plant) if plant is not None else None


def get_research_reference(plant_id):
    """Return the research metadata for a plant, or None if unknown."""
    plant = PLANTS.get(plant_id)
    if plant is None:
        return None
    return deepcopy(plant["research_reference"])


if __name__ == "__main__":
    print(f"PlantPal library loaded: {len(PLANTS)} plants")
    for item in list_plants():
        print(f"- {item['id']}: {item['common_name']} ({item['scientific_name']})")
