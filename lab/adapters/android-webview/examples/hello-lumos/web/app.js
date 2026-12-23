(function(){
  const status=document.getElementById("status");
  let token=null;
  window.addEventListener("lumos-auth-token",event=>{token=event.detail;window.__lumosAuthReady=true;check();});
  async function api(path,options={}){
    if(!token) throw new Error("Authentication token not received");
    const response=await fetch(path,{...options,headers:{
      ...(options.headers||{}),Authorization:"Bearer "+token,
      ...(options.body?{"Content-Type":"application/json"}:{})
    }});
    if(!response.ok) throw new Error("API returned HTTP "+response.status);
    return response.json();
  }
  async function check(){
    try{
      const result=await api("/api/health");
      status.textContent=result.message+" · "+result.app;
      status.dataset.state="ready";
    }catch(error){status.textContent="Service check failed: "+error.message;}
  }
  document.getElementById("check").addEventListener("click",check);
  window.lumosSmokeApi=api;
})();
