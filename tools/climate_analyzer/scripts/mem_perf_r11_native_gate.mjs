// R11 endurance under the actual R12+ direct-close policy.
// TTL expiration is a different lifecycle route and must not substitute
// for native close evidence.
export function nativeRecoveryProblems(initial, observation, cycle) {
 const b=initial?.reaper??{}, r=observation?.reaper??{};
 const problems=[];
 function count(x,k){const v=x[k]??0;return Number.isSafeInteger(v)&&v>=0?v:NaN;}
 if(r.status!=='running'||r.policy_verified!==true||
    r.disconnect_policy!=='native close; no reconnect retention; versioned direct close')
   problems.push('native disconnect policy not verified');
 if(r.active_sessions!==1)problems.push('sentinel not sole active session');
 if(r.disconnected_sessions!==0)problems.push('disconnected storage not empty');
 if(r.allocator_recovery_pending!==false)problems.push('allocator recovery pending');
 if(r.pending_retired_finalization!==0)problems.push('retired finalization pending');
 if(r.stopping_script_threads!==0)problems.push('script runner still stopping');
 for(const k of ['shutdown_failures','retired_clear_failures'])
   if(count(r,k)!==0)problems.push(k);
 for(const k of ['native_closes','closed_on_disconnect','disconnect_events'])
   if(count(r,k)-count(b,k)!==cycle)problems.push(k+' delta differs from completed cycle count');
 if(count(r,'expired_reaped')!==count(b,'expired_reaped'))problems.push('unexpected TTL expiration route');
 if(cycle>0){
   if(r.last_post_session_recovery?.status!=='complete')problems.push('post-disconnect recovery not complete');
   const n=observation?.recovery?.completed_probes, start=initial?.recovery?.completed_probes;
   if(!Number.isSafeInteger(n)||!Number.isSafeInteger(start)||n-start<cycle)
     problems.push('recovery probe count did not advance');
 }
 return problems;
}
