'use strict';
const http=require('node:http'),fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const {Pool}=require('pg');
if(!process.env.DATABASE_URL)throw Error('DATABASE_URL required');
const pool=new Pool({connectionString:process.env.DATABASE_URL});
const page=fs.readFileSync(path.join(__dirname,'index.html'));
const json=(res,code,data)=>{res.writeHead(code,{'Content-Type':'application/json; charset=utf-8','Cache-Control':'no-store','X-Content-Type-Options':'nosniff'});res.end(JSON.stringify(data))};
async function body(req){let str='';for await(const chunk of req){str+=chunk;if(Buffer.byteLength(str)>4096)throw Error('invalid body')}return JSON.parse(str)}
const server=http.createServer(async(req,res)=>{
try{
const url=new URL(req.url,'http://localhost');
if(req.method==='GET'&&url.pathname==='/'){res.writeHead(200,{'Content-Type':'text/html; charset=utf-8','Cache-Control':'no-cache'});return res.end(page)}
if(req.method==='GET'&&url.pathname==='/healthz'){await pool.query('SELECT 1');return json(res,200,{ok:true})}
if(url.pathname!=='/api/leaderboard')return json(res,404,{error:'Not found'});
if(req.method==='GET'){let r=await pool.query('SELECT nickname, score FROM tower_ranks_v4 ORDER BY score DESC, achieved_at ASC, player_key ASC LIMIT 100');return json(res,200,{entries:r.rows})}
if(req.method!=='POST')return json(res,405,{error:'Method not allowed'});
let v;try{v=await body(req)}catch{return json(res,400,{error:'Invalid request'})}
if(!v||typeof v.nickname!=='string'||typeof v.token!=='string'||!Number.isSafeInteger(v.score)||v.score<1||v.score>100000)return json(res,400,{error:'Invalid score or nickname'});
let nick=v.nickname.trim();if(!/^[\p{L}\p{N} _-]{1,20}$/u.test(nick)||!/^[a-f0-9-]{72}$/i.test(v.token))return json(res,400,{error:'Invalid nickname or player token'});
let key=crypto.createHash('sha256').update(v.token).digest('hex');
await pool.query('INSERT INTO tower_ranks_v4(player_key,nickname,score) VALUES($1,$2,$3) ON CONFLICT(player_key) DO UPDATE SET nickname=EXCLUDED.nickname,score=EXCLUDED.score,achieved_at=NOW() WHERE EXCLUDED.score>tower_ranks_v4.score',[key,nick,v.score]);
return json(res,200,{ok:true});
}catch(e){console.error('Leaderboard request failed:',e.message);if(!res.headersSent)json(res,503,{error:'Leaderboard temporarily unavailable'});else res.end()}
});
async function main(){await pool.query('CREATE TABLE IF NOT EXISTS tower_ranks_v4 (player_key TEXT PRIMARY KEY,nickname VARCHAR(20) NOT NULL,score INTEGER NOT NULL CHECK(score>0),achieved_at TIMESTAMPTZ NOT NULL DEFAULT NOW())');server.listen(Number(process.env.PORT)||3000,'0.0.0.0')}
main().catch(e=>{console.error(e.message);process.exit(1)});
