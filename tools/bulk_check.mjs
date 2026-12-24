// Checks a whole product range: node tools/bulk_check.mjs range.csv > report.csv
// The input needs a header row with a product or name column and an ingredients or INCI column.
import {readFileSync} from "node:fs";
const root=new URL("../",import.meta.url), read=f=>readFileSync(new URL(f,root),"utf8");
const {makeCheck,unread}=new Function(read("checker.js")+";return {makeCheck,unread}")();
const check=makeCheck(JSON.parse(read("substances.json")).map(s=>({...s,n:0})),JSON.parse(read("banned.json")).banned);

function rows(text){
  const sep=(text.split("\n")[0].match(/;/g)||[]).length>(text.split("\n")[0].match(/,/g)||[]).length?";":",";
  const out=[[""]]; let quoted=false;
  for(let i=0;i<text.length;i++){
    const c=text[i], row=out.at(-1);
    if(quoted){ if(c!=='"') row[row.length-1]+=c; else if(text[i+1]==='"'){row[row.length-1]+=c;i++} else quoted=false }
    else if(c==='"') quoted=true;
    else if(c===sep) row.push("");
    else if(c==="\n") out.push([""]);
    else if(c!=="\r") row[row.length-1]+=c;
  }
  return out.filter(r=>r.some(x=>x.trim()));
}
// A cell that starts with = + - or @ would run as a formula in a spreadsheet.
const cell=x=>'"'+String(x).replace(/^(?=[=+\-@\t])/,"'").replace(/"/g,'""')+'"';

const [head,...body]=rows(readFileSync(process.argv[2],"utf8").replace(/^\ufeff/,""));
// The first pattern that fits any column wins, so "Ingredient List" is chosen over "Main Ingredients".
const col=(...res)=>{for(const re of res){const i=head.findIndex(h=>re.test(h.trim()));if(i>=0)return i} return -1};
const name=col(/^(product|produit)([ _-]?(name|title))?$|^nom du produit$/i,/^(name|title|nom|titre)$/i,/product|produit|name|title|nom|titre/i);
const inci=col(/\binci\b/i,/^(full )?ingr[eé]dients?([ _-]?list)?$|^liste des ingr[eé]dients$/i,/ingr[eé]dient/i);
if(name<0||inci<0){ console.error("Needs a product column and an ingredients column. Found: "+head.join(", ")); process.exit(2) }
console.error(`Read ${body.length} products from the columns "${head[name]}" and "${head[inci]}".`);
const report=body.map(r=>{
  const text=(r[inci]||"").trim(), f=check(text), ban=f.some(x=>x.s.rule==="flag");
  return [r[name]||"",!text?"No ingredient list given":ban?"Banned ingredient":unread(text)?"Couldn’t read: no commas between ingredients":f.length?"Check how it’s used":"No match",f.map(x=>x.p).join("; "),f.map(x=>x.s.says).join(" ")];
});
console.log("\ufeff"+[["Product","Result","Ingredient","Why"],...report].map(r=>r.map(cell).join(",")).join("\r\n"));
