import test from 'node:test';
import assert from 'node:assert/strict';
import {nativeRecoveryProblems as check} from './mem_perf_r11_native_gate.mjs';
function receipt(cycle=0){
 return {reaper:{status:'running',policy_verified:true,
  disconnect_policy:'native close; no reconnect retention; versioned direct close',
  active_sessions:1,disconnected_sessions:0,allocator_recovery_pending:false,
  pending_retired_finalization:0,stopping_script_threads:0,shutdown_failures:0,
  retired_clear_failures:0,expired_reaped:0,native_closes:cycle,
  closed_on_disconnect:cycle,disconnect_events:cycle,
  last_post_session_recovery:{status:'complete'}},
  recovery:{completed_probes:cycle}};
}
test('direct close requires no TTL expiration',()=>{
 assert.deepEqual(check(receipt(),receipt(1),1),[]);
 assert.deepEqual(check(receipt(),receipt(50),50),[]);
});
test('TTL-only or failed shutdown is not qualified',()=>{
 const r=receipt(1);r.reaper.native_closes=0;r.reaper.expired_reaped=1;
 assert(check(receipt(),r,1).length>=2);
 r.reaper.shutdown_failures=1;
 assert(check(receipt(),r,1).includes('shutdown_failures'));
});
test('missing native policy, active sentinel loss, retired resources or recovery failure are rejected',()=>{
 for(const [k,v] of [['policy_verified',false],['active_sessions',0],['disconnected_sessions',1],
  ['pending_retired_finalization',1],['stopping_script_threads',1],['allocator_recovery_pending',true],
  ['closed_on_disconnect',0],['retired_clear_failures',1],['last_post_session_recovery',{status:'unavailable'}]]){
   const r=receipt(1);r.reaper[k]=v;assert(check(receipt(),r,1).length,k);
 }
 const r=receipt(1);r.recovery.completed_probes=0;assert(check(receipt(),r,1).length);
});
