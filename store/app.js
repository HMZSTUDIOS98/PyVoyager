const examples = [
 {name:"Voyager Notes",category:"Üretkenlik",icon:"✎",description:"Notlarını hızlıca kaydetmek için örnek eklenti."},
 {name:"Aurora Themes",category:"Görünüm",icon:"✦",description:"Renk paletleriyle tarayıcı görünümünü kişiselleştirme fikri."},
 {name:"Focus Timer",category:"Üretkenlik",icon:"◷",description:"Odaklanma ve mola sürelerini takip eden örnek araç."},
 {name:"Reading Shelf",category:"Okuma",icon:"▤",description:"Okumak istediğin yazıları düzenlemek için örnek koleksiyon."},
 {name:"Tab Colors",category:"Görünüm",icon:"◈",description:"Sekmeleri renklerle ayırt etmeye yönelik örnek eklenti."},
 {name:"Daily Clock",category:"Araçlar",icon:"◴",description:"Saat ve tarih göstergesi için örnek araç."}
];
const entries=publishedEntries.length ? publishedEntries : examples;
if(publishedEntries.length) document.querySelector(".note").textContent="Yayımlanan eklentiler";
const search=document.querySelector("#search"), filters=document.querySelector("#filters"), cards=document.querySelector("#cards"), dialog=document.querySelector("#detail");
let category="Tümü";
function render(){
 filters.replaceChildren();
 for(const name of ["Tümü",...new Set(entries.map(e=>e.category))]){
  const b=document.createElement("button");b.textContent=name;b.classList.toggle("active",name===category);b.setAttribute("aria-pressed",String(name===category));b.onclick=()=>{category=name;render()};filters.append(b);
 }
 cards.replaceChildren();
 const results=entries.filter(e=>(category==="Tümü"||e.category===category)&&[e.name,e.category,e.description].join(" ").toLocaleLowerCase("tr").includes(search.value.trim().toLocaleLowerCase("tr")));
 document.querySelector("#count").textContent=results.length+" sonuç";
 if(!results.length){const p=document.createElement("p");p.textContent="Eşleşen eklenti bulunamadı.";cards.append(p)}
 for(const e of results){
  const card=document.createElement("article");card.className="card";
  for(const [tag,cls,value] of [["div","icon",e.icon],["h3","",e.name],["span","tag",e.category],["p","",e.description]]){
   const el=document.createElement(tag);el.className=cls;if(cls==="icon")el.append(iconSvg(value));else el.textContent=value;card.append(el);
  }
  const b=document.createElement("button");b.textContent="Ayrıntılar";b.onclick=()=>{
   const content=document.querySelector("#detailContent");content.replaceChildren();
   for(const [tag,value] of [["h2",e.name],["p",e.category],["p",e.description],["p",e.url ? "Proje sayfası" : "Örnek kart · Kurulum henüz kullanılabilir değil."]]){
    const el=document.createElement(tag);el.textContent=value;content.append(el);
   }if(e.url && /^https?:\/\//i.test(e.url)){const a=document.createElement("a");a.href=e.url;a.textContent="Proje sayfasını aç";content.append(a)}dialog.showModal();
  };card.append(b);cards.append(card);
 }
}
search.addEventListener("input",render);document.querySelector("#close").onclick=()=>dialog.close();render();
