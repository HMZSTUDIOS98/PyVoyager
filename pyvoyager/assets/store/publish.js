document.querySelector("#submission").addEventListener("submit", event => {
 event.preventDefault();
 const data=Object.fromEntries(new FormData(event.currentTarget));
 if(!/^https?:\/\//i.test(data.url)) return;
 const target=new URL("https://github.com/HMZSTUDIOS98/PyVoyager-Store/issues/new");
 target.searchParams.set("title","Eklenti başvurusu: "+data.name);
 target.searchParams.set("body","Katalog başvurusu\n\n```json\n"+JSON.stringify(data,null,2)+"\n```");
 location.href=target.toString();
});
