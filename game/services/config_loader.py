import json, os
from typing import Dict, List, Tuple
from game.models.character import Attack, CharacterDef
from game.models.question import Question
from game.core.assets import get_asset_path

def load_characters(json_rel_path: str) -> Tuple[bool, int, List[CharacterDef]]:
    path = get_asset_path(json_rel_path)
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    allow_mirror = bool(data.get("allow_mirror_picks", True))
    default_hp   = int(data.get("default_player_hp", 24))
    roster: List[CharacterDef] = []
    for c in data.get("characters", []):
        att = [Attack(a.get("name","Attack"), int(a.get("damage",5)), a.get("type",""), a.get("grade","easy"))
               for a in c.get("attacks",[])]
        roster.append(CharacterDef(
            key=c.get("key") or c.get("name"),
            name=c.get("name",""),
            base_hp=int(c.get("hp", default_hp)),
            color=tuple(c.get("color",[200,200,200])),
            image_path=c.get("image"),
            scale=float(c.get("scale",1.0)),
            attacks=att,
            blurb=c.get("blurb","")
        ))
    return allow_mirror, default_hp, roster

def load_questions(json_rel_path: str) -> Dict[str, List[Question]]:
    path = get_asset_path(json_rel_path)
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    grades = data.get("grades", {}) if "grades" in data else data
    bank: Dict[str, List[Question]] = {}
    for gkey, items in grades.items():
        lst: List[Question] = []
        for it in items:
            ch = list(it.get("choices", []))
            if not ch: continue
            ans = max(0, min(int(it.get("answer", 0)), len(ch)-1))
            lst.append(Question(q=str(it.get("q","")), choices=ch, answer_index=ans, image=it.get("image")))
        bank[gkey] = lst
    return bank