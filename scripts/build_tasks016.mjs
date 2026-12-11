import fs from 'node:fs/promises';
import path from 'node:path';
import {Workbook,SpreadsheetFile} from '@oai/artifact-tool';
const root=path.resolve(process.argv[2] || 'runs/dev-tasks-009');
const tasks=JSON.parse(await fs.readFile(path.join(root,'tasks.json'),'utf8'));
const previewDir=path.resolve(process.argv[3] || '../../work/tasks009/previews');await fs.mkdir(previewDir,{recursive:true});
const audits=[];
for(const task of tasks){
 const spec=JSON.parse(await fs.readFile(path.join(root,'build',task.id+'.json'),'utf8'));
 const wb=Workbook.create();const sheets={};
 for(const name of Object.keys(spec.inputs))sheets[name]=wb.worksheets.add(name);
 for(const [name,cells] of Object.entries(spec.inputs)){
  const sh=sheets[name];sh.showGridLines=true;
  for(const [a,v] of Object.entries(cells))if(v!==null)sh.getRange(a).values=[[v]];
  const used=sh.getUsedRange();used.format.font={name:'Arial',size:10};used.format.rowHeight=21;used.format.columnWidth=24;
 }
 for(const o of task.output_cells){const cell=sheets[o.sheet].getRange(o.cell);cell.format.fill='#FFF2CC';cell.format.columnWidth=18;}
 const formats={
  months:[['Feuil1','A1:B1','yyyy-mm-dd']],
  unique_dates:[['Sheet1','B4:B36','yyyy-mm-dd'],['Sheet1','F3:H3','yyyy-mm']],
  earliest:[['Sheet2','B2:B20','yyyy-mm-dd'],['Sheet2','E2:E4','yyyy-mm-dd']],
  ending:[['End Of Month Balance','A2:A81','yyyy-mm-dd'],['End Of Month Balance','D4:D16','yyyy-mm-dd']],
  hours:[['Sheet1','B3:F10','[h]:mm']],
  delivery:['A','C','E'].map(c=>['Example',`${c}2:${c}6`,'yyyy-mm-dd hh:mm']).concat(['B','D','F'].map(c=>['Example',`${c}2:${c}6`,'hh:mm']))
 };
 for(const [name,range,format] of formats[task.kind]||[])sheets[name].getRange(range).setNumberFormat(format);
 // Source addresses are retained. Public inputs contain no previous solution formulas.
 wb.recalculate();
 const inspected=await wb.inspect({kind:'sheet',include:'id,name',maxChars:1200});
 audits.push({id:task.id,inspection:inspected.ndjson});
 for(const [name,sh] of Object.entries(sheets)){
  const cells=[...Object.keys(spec.inputs[name]),...task.output_cells.filter(o=>o.sheet===name).map(o=>o.cell)];
  if(!cells.length)continue;
  const col=a=>{let n=0;for(const c of a.match(/[A-Z]+/)[0])n=n*26+c.charCodeAt(0)-64;return n;};
  const cn=n=>{let s='';while(n){n--;s=String.fromCharCode(65+n%26)+s;n=Math.floor(n/26);}return s;};
  const minCol=Math.min(...cells.map(col)),maxCol=Math.max(...cells.map(col));
  const minRow=Math.min(...cells.map(a=>+a.match(/[0-9]+/)[0]));
  const maxRow=Math.max(...cells.map(a=>+a.match(/[0-9]+/)[0]));
  const range=`${cn(minCol)}${minRow}:${cn(maxCol)}${Math.min(maxRow,minRow+19)}`;
  const png=await wb.render({sheetName:name,range,scale:1,format:'png'});
  await fs.writeFile(path.join(previewDir,task.id+'-'+name.replace(/[^A-Za-z0-9]/g,'_')+'.png'),new Uint8Array(await png.arrayBuffer()));
 }
 await (await SpreadsheetFile.exportXlsx(wb)).save(path.join(root,'public',task.id,'initial.xlsx'));
 for(const [name,cells] of Object.entries(spec.reference_formulas))for(const [a,f] of Object.entries(cells))sheets[name].getRange(a).formulas=[[f]];
 wb.recalculate();
 await (await SpreadsheetFile.exportXlsx(wb)).save(path.join(root,'private',task.id,'reference.xlsx'));
 console.log('built',task.id);
}
await fs.writeFile(path.join(root,'artifact-inspection.json'),JSON.stringify(audits,null,2));
