export default{async fetch(req){const u=new URL(req.url);const cors={"Access-Control-Allow-Origin":"*","Content-Type":"application/json"};
if(u.pathname==="/health")return new Response(JSON.stringify({ok:true,service:"git-forge",repo:"https://github.com/PalmAi-team/git-forge"}),{headers:cors});
if(u.pathname==="/api/info")return new Response(JSON.stringify({name:"Git Forge",owner:"Jayden Imel",business:"Palmy Flask Business",npm:"@palmy-flask/git-forge"}),{headers:cors});
return new Response(JSON.stringify({error:"not found",endpoints:["/health","/api/info"]}),{status:404,headers:cors})}}
