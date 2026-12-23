# 3D stadyum motorunun varlıkları ve lisansları

`varlik/` klasöründeki dosyalar MakeHuman'ın CC0 1.0 (kamu malı) varlıklarından türetildi. CC0 kaynak göstermeyi şart koşmaz; dosyaların nereden geldiği bilinsin diye yazıldı.

| Dosya | Neden türetildi | Lisans |
| --- | --- | --- |
| `oyuncu.bin`, `oyuncu.json` | MakeHuman `base.obj` gövdesi, `default.mhskel` iskeleti, `default_weights.mhw` ağırlıkları ve altı gövde hedefi (`.target`); saç, kaş, göz, takım elbise ve ayakkabı geometrileri. Forma, şort, çorap, eldiven bu gövdeden kesilip yeniden biçimlendirildi, iskelet 24 kemiğe indirildi | CC0 1.0 |
| `ten1.jpg` – `ten7.jpg` | MakeHuman ten dokuları, küçültüldü | CC0 1.0 |
| `sac1`, `sac2`, `sac3`, `sac5`, `sac6`, `sac7` (`.webp`) | MakeHuman saç dokuları, griye çevrildi (renk oyuncudan gelir) | CC0 1.0 |
| `kas.webp`, `goz.jpg` | MakeHuman kaş ve göz dokuları | CC0 1.0 |
| `kumas_n.jpg` | MakeHuman takım elbisesinin kıvrım dokusu | CC0 1.0 |
| `seyirci_renk.webp`, `seyirci_maske.webp` | Aynı insan modelinin bu motorla çekilmiş küçük görüntüleri (tribün) | CC0 1.0 |

Kaynaklar:

- MakeHuman çekirdek varlıkları: https://github.com/makehumancommunity/makehuman (lisans metni `LICENSE.ASSETS.md`: CC0 1.0).
- MakeHuman sistem varlıkları paketi: `makehuman_system_assets_cc0.zip`, http://www.makehumancommunity.org. Paket listesindeki 94 varlığın hepsinde `license: CC0` yazar. SHA-256 `b542127a8e25547c7c29c19f2d1d2adb9a664c80396ecd694095dbc8028a0107`, VirusTotal 0/64 (22 Aralık 2026).

Marka, arma, kulüp forması ve gerçek kişi yüzü yoktur. Ayakkabının yalnız geometrisi alındı, markayı andıran dokusu kullanılmadı. Stadyum, çim, top, kale, bayraklar ve reklam panoları koddan çizilir. Çizim kitaplığı three.js (MIT) `templates/tekrar3d/` içindedir.
