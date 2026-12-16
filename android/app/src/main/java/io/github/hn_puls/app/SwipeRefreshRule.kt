package io.github.hn_puls.app

/**
 * 당겨서 새로고침(SwipeRefreshLayout) 조건 (v2.1.8)
 *
 * 화면이 맨 위(scrollY == 0)이고, 설정 창·수정 창 같은 바텀시트나 공지·권한 팝업·잠금 화면이
 * 하나도 열려 있지 않을 때만 당겨서 새로고침을 허용한다.
 * 웹 소스(index.html)를 건드리지 않도록, 페이지가 뜬 뒤 MainActivity 가 감시 스크립트를 한 번 주입해
 * 열림 상태가 바뀔 때만 HnNative.setRefreshBlocked(true/false) 를 부른다.
 */
object SwipeRefreshRule {

    /** 웹 화면에서 열림으로 보는 것들 — 바텀시트, 배경막, 공지 팝업, 알림 권한 팝업, 잠금 화면 */
    const val OVERLAY_SELECTOR =
        ".sheet:not([hidden]),.veil.on,.ntcpop:not([hidden]),.permask:not([hidden]),#lock:not([hidden])"

    /** true 를 돌려주면 SwipeRefreshLayout 이 당겨서 새로고침을 시작하지 않는다(스크롤을 넘긴다) */
    fun shouldBlockPull(scrollY: Int, overlayOpen: Boolean): Boolean = scrollY > 0 || overlayOpen

    /** 페이지 로드 뒤 한 번 주입하는 감시 스크립트 (웹 파일은 수정하지 않는다) */
    val GUARD_JS: String = """
(function(){
  try{
    if(window.__hnSwipeGuard){ window.__hnSwipeGuard(); return; }
    var SEL='$OVERLAY_SELECTOR';
    var last=null;
    function chk(){
      var b=false;
      try{ b=!!document.querySelector(SEL); }catch(e){}
      if(b!==last){
        last=b;
        try{ if(window.HnNative&&HnNative.setRefreshBlocked) HnNative.setRefreshBlocked(b); }catch(e){}
      }
    }
    window.__hnSwipeGuard=chk;
    try{
      var mo=new MutationObserver(chk);
      mo.observe(document.documentElement,{subtree:true,childList:true,attributes:true,attributeFilter:['hidden','class','style']});
      window.__hnSwipeMo=mo;
    }catch(e){}
    document.addEventListener('visibilitychange',chk);
    chk();
  }catch(e){}
})();
""".trimIndent()
}
