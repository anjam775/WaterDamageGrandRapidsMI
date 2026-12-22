(function(){
  var f=document.getElementById('lead-form');
  if(!f)return;
  var s=document.getElementById('form-status');
  f.addEventListener('submit',function(e){
    e.preventDefault();
    s.textContent='Sending...';
    fetch('/api/lead',{method:'POST',body:new FormData(f)})
      .then(function(r){return r.json().catch(function(){return{ok:false}})})
      .then(function(d){
        if(d.ok){f.reset();s.textContent='Thanks. Your request was sent. For a faster connection, call the number above.';}
        else{s.textContent=d.error||'Sorry, the form could not be sent. Please call instead.';}
      })
      .catch(function(){s.textContent='Sorry, the form could not be sent. Please call instead.';});
  });
})();
