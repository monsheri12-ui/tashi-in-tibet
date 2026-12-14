"""Build short-lived indexes during initialization, preserving insertion order and first matches."""
def indexed(name,raw):
    source=raw.decode()
    def edit(a,b):
        nonlocal source
        if source.count(a)!=1:raise ValueError(a)
        source=source.replace(a,b)
    if name.endswith('game-08.js'):
        target="const boFields=new Set(['bo','answerBo','replyBo','cue','reading','thought','focusBo','prefix','suffix','answer','explanationBo','contextBo']);"
        edit(target,target+"""
 const byAnswer=new Map();
 for(const action of actions)for(const answer of [action.canonical.bo,...action.acceptedAnswersBo]){
  const key=normalize(answer);
  if(!byAnswer.has(key))byAnswer.set(key,action);
 }""")
        edit("actions.find(a=>[a.canonical.bo,...a.acceptedAnswersBo].some(x=>normalize(x)===normalize(combined)))","byAnswer.get(normalize(combined))")
    if name.endswith('game-27.js'):
        edit("   register();\n   for (const arc of catalog.arcs)", "   register();\n   const knownIds=new Set(data.phrases.map(p=>p.id));\n   for (const arc of catalog.arcs)")
        edit("if (!data.phrases.some(phrase => phrase.id === id)) data.phrases.push({ id, taskId: task.id, bo: row.bo,","if (!knownIds.has(id)){knownIds.add(id);data.phrases.push({ id, taskId: task.id, bo: row.bo,")
        edit("      remember(row.ru, row.en, undefined);","      }\n      remember(row.ru, row.en, undefined);")
        for anchor,trans,tests in [
            ("data.collectionQuestsVersion=1;","s=>typeof s==='string'?norm(s):s",[
             ("data.lexicon.some(w=>norm(w.bo)===norm(bo)&&norm(w.ru)===norm(ru))","hasWord(bo,ru)"),
             ("data.phrases.some(p=>norm(p.bo)===norm(bo)&&norm(p.ru)===norm(t.ru))","hasPhrase(bo,t.ru)")]),
            ("data.everydayQuestsVersion=1;","s=>s",[
             ("data.phrases.some(p=>norm(p.bo)===norm(answer)&&p.ru===ru)","hasPhrase(answer,ru)"),
             ("data.lexicon.some(w=>norm(w.bo)===norm(bo)&&w.ru===ru)","hasWord(bo,ru)")])]:
            edit(anchor,anchor+"""
  const normalizeRu="""+trans+""";
  function lookup(list){
   const index=new Map();
   function seen(bo,ru){
    const key=norm(bo),value=normalizeRu(ru);
    let group=index.get(key);
    if(!group){group=new Set();index.set(key,group);}
    if(group.has(value))return true;
    group.add(value);return false;
   }
   for(const item of list)seen(item.bo,item.ru);
   return seen;
  }
  const hasWord=lookup(data.lexicon),hasPhrase=lookup(data.phrases);
  """)
            for a,b in tests:edit(a,b)
    return source.encode()
