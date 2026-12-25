// Optional browser-API simulation (Node.js, no external packages).
const fs = require("node:fs"), vm = require("node:vm"), assert = require("node:assert/strict");
const template = fs.readFileSync(require("node:path").join(__dirname, "../components/speech_player.html"), "utf8");
const script = template.match(/<script>\s*([\s\S]*?)<\/script>/)[1];
function setup(language, voices, available=true){
  const elements = Object.fromEntries(["play","stop","status","voice-data"].map(id => [id,{
    textContent:"", disabled:false, events:{}, addEventListener(name,cb){this.events[name]=cb;}
  }]));
  elements["voice-data"].textContent=JSON.stringify({text:"First sentence.\nSecond sentence.",language});
  const utterances=[];
  const synth={getVoices:()=>voices,speak:u=>utterances.push(u),cancel(){this.cancelled=true;}};
  vm.runInNewContext(script, {
    document:{documentElement:{},getElementById:id=>elements[id]},
    window:{speechSynthesis:available?synth:undefined,addEventListener(){}},
    SpeechSynthesisUtterance: function(text){this.text=text;}
  });
  return {elements,utterances,synth,click:id=>elements[id].events.click()};
}
let x=setup("hi-IN",[{lang:"hi-IN",localService:false},{lang:"hi-IN",localService:true}]);
x.click("play");assert.equal(x.utterances.length,1);assert.equal(x.utterances[0].voice.localService,true);
x.utterances[0].onend();assert.equal(x.utterances.length,2);
x.click("stop");assert.equal(x.synth.cancelled,true);x.utterances[1].onend();assert.equal(x.utterances.length,2);
x=setup("hi-IN",[{lang:"en-IN",localService:true},{lang:"hi-IN",localService:false}]);
x.click("play");assert.equal(x.utterances.length,0);assert.match(x.elements.status.textContent,/हिंदी/);
x=setup("en-IN",[],false);assert.equal(x.elements.play.disabled,true);
console.log("Speech player simulation: local voice selection, chunking, stop, no voice and unsupported browser passed.");
