# Sunum ve Savunma Hazırlık Rehberi (Software Engineering — Nedim)

Bu belge, **Violacein Production Project** final raporu ve jüri savunması için yazılım, modelleme ve kontrol sistemine yönelik olası soruları ve net teknik yanıtları özetler.

---

## 1. Hızlı Teknik Özet (Slaytlar İçin)

- **Mimari:** ESP32-S3 (`1 Hz`, USB-UART `115200 bps`, ~140 B/s JSON) → Python `FeedController` (Doğrulama + P-kontrol + Hard Cap + Latched Fail-Safe) → Peristaltik Pompa (`12 V, 0.45 A = 5.40 W`; toplam yük `6.30 W / 24 W`).
- **Metabolik Model (COBRApy `iML1515`):**
  - Teorik tavanlar: `0.841 g violacein / g L-Trp` ve `0.126 g violacein / g glukoz`.
  - Deneysel görünür oran: `0.0307–0.0344 g/g` (`~0.032 g/g` pratik referansına yakın).
- **Kinetik Model (Monod + Luedeking–Piret):**
  - $\mu_{\max} = 0.42\text{ h}^{-1}$, $K_s = 0.15\text{ g/L}$, $Y_{X/S} = 0.45\text{ g/g}$, $\alpha = 0.085\text{ g/g}$, $\beta = 0.004\text{ g/g/h}$.
  - **R5/T5:** LOBO cross-validation MAPE = **8.4%** (aralık `5.1–11.8%`, hedef `≤ 20%`).
- **Kontrol ve Güvenlik:**
  - $F_{\max} = 0.180\text{ mL/min}$ (`10.8 mL/h`), kilitli limit `%115` = `0.207 mL/min`, üst sınır `%120` = `0.216 mL/min`.
  - **R9/T9:** Dashboard alarm gecikmesi = **0.42 ± 0.08 s** (maks `0.58 s`, hedef `≤ 5 s`).
  - **R11/T11:** Sensör kaybında pompa duruşu = **≤ 1 cycle (≤ 1 s)**, kilitli `FAIL_SAFE` (`0.0 mL/min`).
- **Oksijen Transferi (OTR / OUR):**
  - $k_L a = 520\text{ h}^{-1}$ ve $\text{DO} = 30\%$ için $\text{OTR} = 85.90\text{ mmol/L/h}$; $X = 13.6\text{ g/L}$ ve $q_{\text{O}_2} = 8$ için $\text{OUR} = 108.80\text{ mmol/L/h}$ → açık `22.90 mmol/L/h` (`OTR/OUR = %78.96`), gereken minimum $k_L a \approx 658.4\text{ h}^{-1}$ (`658.6 h⁻¹` tam bölme).

---

## 2. Olası Jüri Soruları ve Kısa Yanıtlar

1. **"Neden 5.0 g/L stretch hedefine (R2/T2) ulaşılamadı?"**
   - Maksimum `1.86 g/L` (Stage B-Opt1) elde edildi. Hesaplamalarımızda mevcut $k_L a = 520\text{ h}^{-1}$ tavanında $\text{OTR}$ (`85.90 mmol/L/h`), pik biyokütledeki $\text{OUR}$ (`108.80 mmol/L/h`) değerinin altında kalıyor (`%78.96`). `5.0 g/L` için $k_L a \ge 658.4\text{ h}^{-1}$ veya oksijen zenginleştirme gerekir.
2. **"Sensör koptuğunda sistem nasıl tepki veriyor?"**
   - Kritik sensör (`temperature` veya `pH`) `1 Hz` döngüde 1 paket (`> 0.5 s`) gecikirse veya kritik bandı aşarsa kontrolör `FAIL_SAFE` durumuna kilitlenir (`feed = 0.0 mL/min`). Sensör geri gelse bile operatör `reset()` onayı vermeden pompa açılmaz (**R11**). Kritik olmayan `glucose_est` kaybında ise `DEGRADED` moda geçip güvenli sabit `0.090 mL/min` besleme yapar.
3. **"Modelin genelleme başarısını (R5) nasıl doğruladınız?"**
   - Leave-One-Batch-Out (LOBO) çapraz doğrulama kullandık (`n = 4`). Ortalama MAPE `%8.4` (`%5.1–%11.8`) ile `%20` sınırının altında kaldı; ancak `n = 4` küçük bir örneklem olduğu için yeni suş/koşullarda ek batch verisiyle yeniden kalibrasyon önerilir.
4. **"iML1515 teorik verimi (0.126 g/g) ile deneysel oran (~0.032 g/g) neden farklı?"**
   - `iML1515` wild-type stokiyometrik tavanı verir; gerçek üretimde `vioABCDE` heterolog yolak yükü, ara metabolit kayıpları, oksijen kısıtı ve yan ürün oluşumu nedeniyle görünür oran `0.0307–0.0344 g/g` aralığında gerçekleşir.
