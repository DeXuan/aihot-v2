/** token-dash-decode：解压 window.D（v2 列式编码）回调为原始 7 列结构。
 *
 * 编码见 _metro3d/_shells/slim_token_data.py。解码后 D.sess 与原结构完全一致：
 *   sess[i] = { w, id, t, st, r: [[分,模型,合计,输入,输出,缓存,0], ...] }
 * 其中 col6 恒为 0（原数据中 128857 行全 0，前端一律写 r[6]||0）。
 *
 * 必须在渲染脚本之前执行（token-data.js 之后、主脚本之前）。
 */
(function () {
  var D = window.D;
  if (!D || D.v !== 2 || D.dec) return;   // 已解码或旧格式 → 直通

  function undz(u) { return (u & 1) === 0 ? (u >> 1) : -((u + 1) >> 1); }

  function vdec(b64) {
    var s = atob(b64), out = [], u = 0, sh = 0;
    for (var i = 0; i < s.length; i++) {
      var b = s.charCodeAt(i);
      u |= (b & 0x7f) << sh;
      if (b & 0x80) { sh += 7; }
      else { out.push(undz(u)); u = 0; sh = 0; }
    }
    return out;
  }

  function undlt(v) {
    var o = [], a = 0;
    for (var i = 0; i < v.length; i++) { a = i === 0 ? v[i] : a + v[i]; o.push(a); }
    return o;
  }

  var n = D.n, p = D.p, C = {}, c, k;

  for (k in p) {
    if (k === "c1" || k === "c2x" || k === "c2v") continue;
    c = +k.slice(1);
    C[c] = undlt(vdec(p[k]));
  }

  // col1：定长 7 bit 位打包
  var raw1 = atob(p.c1), c1 = [], acc = 0, nb = 0, bi = 0;
  while (c1.length < n) {
    while (nb < 7) { acc |= raw1.charCodeAt(bi++) << nb; nb += 8; }
    c1.push(acc & 0x7f);
    acc >>= 7;
    nb -= 7;
  }
  C[1] = c1;

  // col2 = col3 + col4，例外按下标覆盖
  var c2 = new Array(n);
  for (var i = 0; i < n; i++) c2[i] = C[3][i] + C[4][i];
  var xe = undlt(vdec(p.c2x)), xv = vdec(p.c2v);
  for (var j = 0; j < xe.length; j++) c2[xe[j]] = xv[j];
  C[2] = c2;

  // 重建会话（保留 w/id/t/st，r 按 cnt 切片）
  var sess = D.sess, off = 0, cnt = D.cnt, s2 = new Array(sess.length);
  for (var si = 0; si < sess.length; si++) {
    var m = cnt[si], r = new Array(m);
    for (var q = 0; q < m; q++, off++) {
      r[q] = [C[0][off], C[1][off], C[2][off], C[3][off], C[4][off], C[5][off], 0];
    }
    s2[si] = { w: sess[si].w, id: sess[si].id, t: sess[si].t, st: sess[si].st, r: r };
  }
  D.sess = s2;
  D.dec = 1;
  // 释放压缩载荷，降低常驻内存
  delete D.p;
  delete D.n;
  delete D.ncol;
  delete D.cnt;
})();