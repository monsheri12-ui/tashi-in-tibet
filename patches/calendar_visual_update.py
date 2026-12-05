"""Derive a reversible visual-only candidate from the verified release."""
from pathlib import Path
import re
import shutil

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BASE = ROOT / "outputs/Tashi-release-ready-2026-12-04"
CANDIDATE = ROOT / "outputs/Tashi-calendar-visual-2026-12-05"


def replace(source, before, after):
    assert source.count(before) == 1, before[:110]
    return source.replace(before, after)


def updates(folder):
    result = {}
    def edit(file, before, after):
        path = folder / file
        source = result.get(file, path.read_text())
        result[file] = replace(source, before, after)

    # The car's bumper belongs to the car even though it crosses the old
    # atlas boundary. Keep the same transparent gap on both adjacent images.
    edit("assets/js/game-00.js",
         '"mobility":[[13,238,510,282],[532,264,509,239],[1051,205,478,298],[20,591,505,337],[546,613,505,305],[1051,626,457,302]]',
         '"mobility":[[13,238,510,282],[532,264,509,239],[1051,205,478,298],[20,591,505,337],[546,613,570,305],[1181,626,327,302]]')

    edit("assets/js/game-19.js",
         '<button data-travel-action="mode" data-travel-value="${mode}"',
         '<button type="button" lang="${lang}" data-travel-action="mode" data-travel-value="${mode}"')
    edit("assets/js/game-19.js",
         '"ru":"Выбери пешую прогулку, автобус или такси. Под каждым вариантом указана плата. Затем посмотрим маршрут.",'
         '"en":"Choose walking, the bus or a taxi. Each option shows its fare. Then look at the route."',
         '"ru":"Выбери, как добраться. Стоимость указана под каждым вариантом.",'
         '"en":"Choose how to travel. The fare is listed under each option."')

    # Keep the opacity at ground level low, where Tashi, people and items sit.
    # The drifting banks remain over the horizon, at the same game weather.
    edit("assets/js/game-08.js", """ if(c.foggy){
  for(let i=0;i<3;i++){
   const x=w*(.15+i*.34+.115*Math.sin(frame*.009+i*2)),y=h*(.36+i*.12);
   const mist=g.createRadialGradient(x,y,0,x,y,Math.max(w*.51,h*.5));
   mist.addColorStop(0,'rgba(220,229,222,.53)');mist.addColorStop(1,'rgba(220,229,222,0)');
   g.fillStyle=mist;g.globalAlpha=c.fogDensity;g.fillRect(0,0,w,h);
  }
 }""", """ if(c.foggy){
  const mist=g.createLinearGradient(0,0,0,h);
  mist.addColorStop(0,'rgba(224,228,222,.08)');
  mist.addColorStop(.27,'rgba(224,228,222,.23)');
  mist.addColorStop(.48,'rgba(224,228,222,.19)');
  mist.addColorStop(.77,'rgba(224,228,222,.03)');
  mist.addColorStop(1,'rgba(224,228,222,0)');
  g.fillStyle=mist;g.globalAlpha=c.fogDensity;g.fillRect(0,0,w,h);
  for(let i=0;i<2;i++){
   const x=w*(.18+i*.57+.16*Math.sin(frame*.008+i*2)),y=h*(.35+i*.13);
   const radius=Math.max(w*.40,h*.46);
   g.save();g.translate(x,y);g.scale(1,Math.min(.42,h*.30/radius));
   const bank=g.createRadialGradient(0,0,0,0,0,radius);
   bank.addColorStop(0,'rgba(230,231,225,.50)');bank.addColorStop(1,'rgba(230,231,225,0)');
   g.fillStyle=bank;g.fillRect(-radius,-radius,2*radius,2*radius);g.restore();
  }
 }""")
    edit("assets/js/game-08.js",
         "g.ellipse(x+i%2*3,height*.855+i*4,1.3,1,0,Math.PI*2)",
         "g.ellipse(x+i%2*3,height*.855+i*4,1.3,1,0,0,Math.PI*2)")

    edit("assets/js/game-09.js", "isPerson,frame:worldFrame,daylight,",
         """isPerson,frame:worldFrame,daylight,
  outdoorConditions(){return GameWeatherArt.exposure(physicalScene(),task)==='outdoor'?GameWeatherArt.resolve(task):null;},
  """)
    edit("assets/js/game-09.js",
         "target.drawImage(wingImage,0,0,span+.5,height);",
         "target.drawImage(wingImage,-2,0,span+2.5,height);")

    edit("assets/js/game-29.js", " function syncGameShell(context){",
         """ const weatherNames={
  rain:['Дождь','Rain'],snow:['Снег','Snow'],sunny:['Солнечно','Sunny'],cloudy:['Облачно','Cloudy'],
  windy:['Ветрено','Windy'],clear_night:['Ясная ночь','Clear night'],fog:['Туман','Fog'],
  hail:['Град','Hail'],thunderstorm:['Гроза','Thunderstorm'],clear:['Ясно','Clear']
 };
 const weatherTerms={sunny:'sun',cloudy:'cloud',windy:'wind',clear_night:'clear'};
 function syncSceneWeather(){
  const note=$('#scene-weather');
  const learning=worldPanel?.kind==='weather-observe'||current?.scene==='weather'&&!worldPanel;
  const condition=learning?null:GameWorld.outdoorConditions()?.condition;
  const names=weatherNames[condition],immersed=state.immersion==='immersed';
  const lexeme=names&&WEATHER_LANGUAGE.weatherLexicon.find(word=>word.id===(weatherTerms[condition]||condition));
  const text=names?(immersed?(lexeme?.bo||weatherP(condition)?.bo):names[GameLocale.language==='en'?1:0]):'';
  if(note.textContent!==text)note.textContent=text;
  note.lang=immersed?'bo':GameLocale.language;
  note.hidden=!text;
 }
 function syncGameShell(context){
  syncSceneWeather();""")

    edit("index.html", '<span id="scene-name"></span>',
         '<span id="scene-name"></span><span id="scene-weather" hidden></span>')

    css = "assets/journey-layout.css"
    result[css] = (folder / css).read_text() + "\n" + (HERE / "narrow-scene.css").read_text()
    return result


def apply_to(folder, before, after):
    changed = updates(folder)
    html = changed['index.html']
    for file in changed:
        if file != 'index.html':
            html = re.sub(rf'({re.escape(file)}\?v=)[^"\s&]+', r'\g<1>' + after, html)
    changed['index.html'] = html.replace("?v=" + before, "?v=" + after)
    for file, payload in changed.items():
        (folder / file).write_text(payload)
    return len(changed)


def build():
    for name, before, after in [('game','1.0.8.17','1.0.8.18'),
                                ('game-developer','dev-1.0.6.17','dev-1.0.6.18')]:
        source = BASE / name
        destination = CANDIDATE / name
        shutil.copytree(source, destination, dirs_exist_ok=True)
        print(name, apply_to(destination,before,after), after)


if __name__ == "__main__":
    build()
