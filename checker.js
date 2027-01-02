// Label checker, used by the page and by tools/bulk_check.mjs. SUBS: substances in recent alerts. BANNED: banned.json.
const norm=s=>s.toLowerCase().normalize("NFKD").replace(/[^a-z0-9]+/g," ").trim();
// Commas separate ingredients, except inside a chemical name such as 2,4- or N,N-.
const cut=t=>t.replace(/^\s*ingredients\s*:?/i,"").replace(/\b(N['’]?),(?=N\b)/gi,"$1 ").split(/,(?=\s)|(?<![\d'’]),|,(?!\d)|[;\n•·|]/).map(s=>s.replace(/^[\s[(]*(may contain|peut contenir)\s*:?/i,"").trim()).filter(Boolean);
// A line break can separate two ingredients or fall inside one name, so lists are read both ways.
const parts=t=>/\n/.test(t)?[...new Set([...cut(t),...cut(t.replace(/\s*\n\s*/g," "))])]:cut(t);
// No commas to split on, so a "no match" would mean nothing.
const unread=t=>cut(t).some(p=>p.length>150);
function forms(p){
  // An amount after the name is dropped, but not the number in Benzophenone-3, a permitted ingredient when Benzophenone is banned.
  const f=[norm(p),norm(p.replace(/\([^)]*\)/g," ")),...[...p.matchAll(/\(([^)]*)\)/g)].map(m=>norm(m[1])),norm(p.replace(/([\s:–-]+[\d.,]+\s*%|(?<!benzophenone)\s+[\d.,]+)\s*$/i,""))];
  if(/\bCI \d{5}/i.test(p)) f.push(...p.split("/").map(norm));
  // Colours are labelled by number: CI 45170, CI45170, C.I. 45170:1
  f.push(...[...p.matchAll(/\bC\.?\s?I\.?\s?(\d{5})(?!\d)/gi)].map(m=>"ci "+m[1]));
  return new Set(f);
}
function makeCheck(SUBS,BANNED){
  const banned=new Map(BANNED.flatMap(b=>b[3].map(n=>[n,b])));
  return text=>{
    const found=[];
    for(const p of parts(text)){
      const full=" "+norm(p)+" ", fs=forms(p), hit=SUBS.filter(s=>s.aliases.some(a=>s.exact?fs.has(norm(a)):full.includes(" "+norm(a)+" ")));
      const b=[...fs].map(f=>banned.get(f)).find(Boolean);
      for(const s of hit) if(!found.some(f=>f.s.key===s.key)) found.push({p,s:b&&b[1]==="flag"&&s.rule==="flag"?{...s,says:s.says+` Annex II, entry ${b[0]}.`}:s});
      if(hit.length) continue;
      if(b&&!found.some(f=>f.s.key==="eu"+b[0])) found.push({p,s:{key:"eu"+b[0],rule:b[1],n:0,says:b[4]?b[4]+` Annex II, entry ${b[0]}.`:b[1]==="flag"?`On the EU’s list of substances banned in cosmetics (Annex II, entry ${b[0]}).`:`Banned in some uses or as part of a group. Check Annex II, entry ${b[0]}: “${b[2]}”`}});
    }
    // Distinctive names are also looked for in the whole text, in case of a stray comma or none at all.
    const all=" "+norm(text)+" ";
    for(const s of SUBS) if(!s.exact&&!found.some(f=>f.s.key===s.key)&&s.aliases.some(a=>all.includes(" "+norm(a)+" "))) found.push({s,p:s.full});
    return found;
  };
}
