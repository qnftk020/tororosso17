from packs.r1_troponin import R1TroponinPack
from packs.r2_creatinine import R2CreatininePack
from packs.r3_potassium import R3PotassiumPack

REGISTRY = {
    "R1": R1TroponinPack,
    "R2": R2CreatininePack,
    "R3": R3PotassiumPack,
}
