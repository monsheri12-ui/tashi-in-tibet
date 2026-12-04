"""Keep restored weekly task records aligned with the approved Tibetan column."""
import json
import re


# References are the IDs in the instructor's workbook, column D.
CORRECTIONS = (
    ("TT-00124", "འཁྲུད་ཀྱི་ཡོད།", "བཀྲུ་ཡི་ཡོད།", ("d6-10",)),
    ("TT-00146", "སྤྲོད་ཀྱི་ཡོད།", "སྤྲད་ཀྱི་ཡོད།",
     ("d0-cook-07","d1-cook-08","d2-cook-08","d3-cook-06","d4-cook-05","d5-23","d6-27")),
    ("TT-00153", "ཁོག་མ་ནང་ལ་", "ཁོག་མའི་ནང་ལ་", ("d1-cook-03","d2-cook-04","d6-22")),
    ("TT-00352", "རྒྱག་གི་ཡོད།", "བརྒྱག་གི་ཡོད།", ("d5-09",)),
)
BY_TASK = {task:(previous,approved) for _,previous,approved,ids in CORRECTIONS for task in ids}


def edit_records(value, previous, approved):
    if isinstance(value,str):
        # Avoid a second prefix when a longer approved syllable ends in the old text.
        pattern=rf"(?<![\u0f40-\u0fbc]){re.escape(previous)}"
        return re.sub(pattern,lambda _:approved,value)
    if isinstance(value,list):
        return [edit_records(entry,previous,approved) for entry in value]
    if isinstance(value,dict):
        return {key:edit_records(entry,previous,approved) for key,entry in value.items()}
    return value


def rewrite_constant(path, name, edit):
    source=path.read_text(encoding="utf-8")
    prefix="const "+name+"="
    start=source.index(prefix)+len(prefix)
    data,length=json.JSONDecoder().raw_decode(source[start:])
    edit(data)
    updated=json.dumps(data,ensure_ascii=False,separators=(",",":"))
    path.write_text(source[:start]+updated+source[start+length:],encoding="utf-8")


def update_tasks(data):
    aliases=data.setdefault("textRevisionAliases",{})
    revised=set()
    for day in data["days"]:
        for index,task in enumerate(day["tasks"]):
            if task["id"] not in BY_TASK:
                continue
            previous,approved=BY_TASK[task["id"]]
            assert task["parts"].count(previous)==1,task["id"]
            revised_task=edit_records(task,previous,approved)
            aliases["".join(task["parts"])]="".join(revised_task["parts"])
            old_answers=task.get("acceptedAnswersBo",[])
            for before,after in zip(old_answers,revised_task.get("acceptedAnswersBo",[])):
                if before!=after:
                    aliases[before]=after
            # The workbook also lists a full answer for this exercise. Keep
            # accepting it when its own row differs from the corrected tile.
            if old_answers:
                revised_task["acceptedAnswersBo"]=list(dict.fromkeys([*revised_task["acceptedAnswersBo"],*old_answers]))
            day["tasks"][index]=revised_task
            revised.add(task["id"])
    assert revised==set(BY_TASK)
    for index,phrase in enumerate(data["phrases"]):
        task=phrase.get("originalTaskId") or phrase.get("id")
        if task in BY_TASK:
            updated=edit_records(phrase,*BY_TASK[task])
            if phrase.get("bo")!=updated.get("bo"):
                aliases[phrase["bo"]]=updated["bo"]
            if phrase.get("acceptedAnswersBo"):
                updated["acceptedAnswersBo"]=list(dict.fromkeys([*updated["acceptedAnswersBo"],*phrase["acceptedAnswersBo"]]))
            data["phrases"][index]=updated


def update_practice(bank):
    for bucket in ("phrases","contextualWords"):
        for index,record in enumerate(bank[bucket]):
            task=record.get("sourcePhraseId")
            if task not in BY_TASK:
                continue
            updated=edit_records(record,*BY_TASK[task])
            if task=="d1-cook-03" and bucket=="contextualWords" and record.get("answer")=="ཁོག་མ་":
                updated["answer"]="ཁོག་མའི་"
            if bucket=="contextualWords":
                original=record["prefix"]+record["answer"]+record["suffix"]
                assert updated["prefix"]+updated["answer"]+updated["suffix"]==edit_records(original,*BY_TASK[task]),updated["id"]
            bank[bucket][index]=updated


def materialize_weekly_language(directory):
    scripts=directory/"assets/js"
    rewrite_constant(scripts/"game-00.js","DATA",update_tasks)
    rewrite_constant(scripts/"game-08.js","PHRASE_REVIEW_GRAMMAR",update_practice)
