// Optional visual regression check. Requires Playwright and installed Chrome.
const {chromium}=require('playwright');
const {pathToFileURL}=require('node:url');
const assert=require('node:assert/strict');
(async()=>{
 const browser=await chromium.launch({channel:'chrome',headless:true});
 try {
 const page=await browser.newPage({viewport:{width:1280,height:940}});
 const errors=[];
 page.on('pageerror',err=>errors.push(String(err)));
 await page.goto(pathToFileURL(process.argv[2]).href);
 await page.waitForSelector('#q0:not(:empty)');
 await page.screenshot({path:process.argv[3],fullPage:true});
 for(const regime of ['surge','light','directional']){
   await page.selectOption('#reg',regime);
   for(const controller of ['hybrid11','pressure','B11']){
     await page.selectOption('#sel0',controller);
     await page.waitForFunction(()=>!document.querySelector('#play').disabled);
     await page.locator('#seek').fill('1350');
     assert.match(await page.textContent('#clock'),/1351/);
   }
 }
 await page.click('#play');
 await page.waitForFunction(()=>document.querySelector('#seek').value>1350);
 await page.click('#play');
 assert.deepEqual(errors,[]);
 console.log('Replays, controller switching, seek and playback passed.');
 } finally {await browser.close()}
})().catch(err=>{console.error(err);process.exitCode=1});
