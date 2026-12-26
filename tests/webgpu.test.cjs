const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const source = fs.readFileSync(path.join(__dirname,'../portable/portable-engine.js'),'utf8');
const {computePi} = require('../portable/portable-engine.js');

function worker(gpu) {
 const context = vm.createContext({navigator:{gpu},module:{exports:{}}});
 vm.runInContext(source,context);
 return context.module.exports;
}

test('CPU fallback handles missing, blocked and lost WebGPU adapters',async()=>{
 for(const gpu of [undefined, {requestAdapter:async()=>null},
  {requestAdapter:async()=>{throw Error('blocked');}},
  {requestAdapter:async()=>({requestDevice:async()=>{throw Error('lost');}})}]){
  const result=await worker(gpu).calculateDigits(3000,'pi','webgpu');
  assert.equal(result.method,'browser');
  assert.ok(result.fallback);
  assert.equal(result.digits,computePi(3000));
 }
});

test('low adapter limits release the device and preserve correctness',async()=>{
 let destroyed=false;
 const gpu={requestAdapter:async()=>({requestDevice:async()=>({
  limits:{maxComputeWorkgroupsPerDimension:1,maxBufferSize:16,maxStorageBufferBindingSize:16},
  destroy(){destroyed=true;}
 })})};
 const result=await worker(gpu).calculateDigits(100,'pi','webgpu');
 assert.match(result.fallback,/limits/);
 assert.equal(result.digits,computePi(100));
 assert.equal(destroyed,true);
});

test('other constants never request a GPU',async()=>{
 let requested=false;
 const engine=worker({requestAdapter:async()=>{requested=true;}});
 const result=await engine.calculateDigits(25,'sqrt2','webgpu');
 assert.equal(result.method,'browser');
 assert.equal(result.digits,'4142135623730950488016887');
 assert.equal(requested,false);
});
