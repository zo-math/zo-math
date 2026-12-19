const fs=require('fs'),{execFileSync}=require('child_process')
process.chdir(__dirname)
for(const name of ['cong','dai-quan-sat']){
  const source='../thu_he_mau/'+name+'.png'
  for(const w of [1920,1600,1280,960]){
    const h=w*9/16,p=name+'-'+w
    execFileSync('ffmpeg',['-loglevel','error','-y','-i',source,'-vf','scale='+w+':'+h+':flags=lanczos',p+'.png'],{windowsHide:true})
    fs.writeFileSync(p+'.svg',`<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}"><image width="${w}" height="${h}" xlink:href="data:image/png;base64,${fs.readFileSync(p+'.png').toString('base64')}"/></svg>`)
  }
  fs.copyFileSync('../thu_he_mau/'+name+'.webp',name+'.webp')
}
