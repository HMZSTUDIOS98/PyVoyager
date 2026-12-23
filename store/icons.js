function iconSvg(key){
 const names={"✎":"notes","✦":"sparkle","◷":"timer","▤":"reading","◈":"tabs","◴":"clock"};
 const img=document.createElement("img");
 img.src="assets/icons/"+(names[key]||"extension")+".svg";
 img.alt="";img.width=48;img.height=48;return img;
}
