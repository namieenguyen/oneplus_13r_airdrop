// Local browser against a simulated KernelSU callback. No phone commands are executed.
const {chromium} = require('playwright-core');
const {pathToFileURL} = require('node:url');
const assert = require('node:assert/strict');
const path = require('node:path');
const {readFileSync} = require('node:fs');
const moduleRoot = process.argv[2] || 'variants/ksu';
const version = readFileSync(path.join(moduleRoot, 'module.prop'), 'utf8').match(/^version=(.+)$/m)[1];
const pageUrl = pathToFileURL(path.resolve(moduleRoot, 'webroot/index.html')).href;
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROME || '/opt/helium-browser-bin/helium',headless:true});
 try {
 const page=await browser.newPage({viewport:{width:390,height:844},colorScheme:'light'});
 const errors=[];
 page.on('pageerror',e=>{ console.log(String(e)); errors.push(String(e)) });
 page.on('console',msg=>{if(msg.type()==='error') {console.log(msg.text()); errors.push(msg.text())}});
 await page.addInitScript(version=>{
    window.commands=[];
    window.state='off';
    window.ksu={exec(cmd,options,callback){
      const verb=cmd.split(' ').pop();
      if(cmd!=='/system/bin/sh /data/adb/modules/kiwi_mosey_13r/webui.sh '+verb || options!=='{}') throw Error('bad bridge call');
      commands.push(verb);
      const on=state==='on';
      const info=['state='+state,'wifi='+(state==='recovery'?'enabled':'connected'),'driver='+(on?'port':'stock'),'wonder='+Number(on),'server='+Number(on),
        'provider='+Number(on),'sender='+(on?'idle':'unknown'),'permissions='+(state==='permissions'?10:0),'freq=5180','rssi=-26','version='+version].join('\n');
      const output=verb==='status'?info:verb==='logs'?'2026-12-30 03:14:18 Loading Wonder and checking platform binding\n2026-12-30 03:14:19 <script>no markup</script>':'';
      setTimeout(()=>{
        if(window.fail && verb==='enable') {window[callback](1,'Radio startup failed. Attempting rollback.','');return;}
        if(verb==='enable') window.state='on';
        if(verb==='disable'||verb==='grant-10') window.state='off';
        window[callback](0,output,'');
      }, verb==='status'?10:200);
    }};
 }, version);
 await page.goto(pageUrl);
 const button=page.locator('#toggle');
 const wait=s=>page.waitForSelector('#hero[data-state="'+s+'"]',{timeout:4500});
 const set=async s=>{await page.evaluate(v=>{window.state=v},s);await page.click('#refresh');await wait(s)};
 await wait('off');
 assert.deepEqual(await page.evaluate(()=>commands),['status']);
 assert.match(await page.innerText('#wifi'),/5 GHz/);
 await page.screenshot({path:'out/ui-off.png',fullPage:true});
 await button.click();
 await wait('busy');
 assert.equal(await button.isDisabled(),true);
 await wait('on');
 assert.equal(await page.innerText('#provider'),'Running');
 assert.match(await page.innerText('#detail'),/Sender idle/);
 await page.emulateMedia({colorScheme:'dark'});
 await page.waitForTimeout(300);
 await page.screenshot({path:'out/ui-on.png',fullPage:true});
 await page.click('summary');
 await page.waitForSelector('#logs li');
 assert.match(await page.innerText('#logs'),/<script>/);
 assert.equal(await page.locator('#logs script').count(),0);
 await button.click(); await wait('off');
 await set('permissions');
 await button.click();
 assert.equal(await page.locator('#needs li').count(),2);
 await page.click('#cancel');
 assert.ok(!await page.evaluate(()=>commands.some(x=>x.startsWith('grant'))));
 await button.click();await page.click('#grant');await wait('off');
 assert.deepEqual(await page.evaluate(()=>commands.filter(x=>!['status','logs'].includes(x))),['enable','disable','grant-10']);
 await page.evaluate(()=>window.fail=true);await button.click();await wait('off');
 assert.match(await page.innerText('#error'),/rollback/);
 await page.setViewportSize({width:320,height:700});
 for(const s of ['blocked','conflict','reboot','recovery','permissions','off','on']){
    await set(s);
    if(s==='reboot') {
      assert.equal(await page.innerText('#title'),'Reboot required');
      assert.equal(await page.innerText('#provider'),'Unknown');
      assert.match(await page.innerText('#note'),/Restart your phone/);
    }
    if(s==='recovery') assert.equal(await page.innerText('#provider'),'Unavailable');
    if(s==='recovery') assert.equal(await page.innerText('#detail'),'Wi-Fi disconnected');
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
    assert.equal(await button.isDisabled(),['blocked','conflict','reboot'].includes(s));
 }
 await page.evaluate(()=>delete window.ksu);
 await page.click('#refresh'); await wait('blocked'); assert.equal(await button.isDisabled(),true);
 assert.deepEqual(errors,[]);
 console.log('PASS WebUI light/dark, 320/390 widths, status-only open, start/stop, busy lock, permission consent, logs as text, failures, recovery and missing bridge');
 } finally {await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
