"""Görüntüleyici için büyük dosyaları 4 MB'lık parçalara böler (isteğe bağlı).

Bazı virüs programları (bizde Avast) yerel sunucudan gelen büyük ikili dosyaları bekletip kesebiliyor:
model yüklenirken takılıyorsa bunu bir kez çalıştırın. Görüntüleyici <veri>/parcalar/ klasörünü görünce
dosyayı parçalarla indirir, birleştirir ve SHA-256 ile doğrular. Orijinal dosyalara dokunulmaz.

    python parcala.py veri            (veri: WebODM görev klasörü; parçalar veri/parcalar/ içine yazılır)
"""
import hashlib
import json
import sys
from pathlib import Path

PARCA = 4 * 1024 * 1024
DOSYALAR = {"model": "odm_texturing/odm_textured_model_geo.glb", "nokta": "odm_georeferencing/odm_georeferenced_model.laz"}


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    veri = Path(sys.argv[1])
    hedef = Path(sys.argv[2]) if len(sys.argv) > 2 else veri / "parcalar"
    hedef.mkdir(parents=True, exist_ok=True)
    for ad, yol in DOSYALAR.items():
        kaynak = veri / yol
        if not kaynak.exists():
            print(f"{yol} yok, atlandı")
            continue
        veri_b = kaynak.read_bytes()
        parcalar = []
        for i in range(0, len(veri_b), PARCA):
            p = f"{ad}_{i // PARCA:03d}.bin"
            (hedef / p).write_bytes(veri_b[i: i + PARCA])
            parcalar.append(p)
        liste = {"kaynak": yol, "boyut": len(veri_b), "sha256": hashlib.sha256(veri_b).hexdigest(), "parcalar": parcalar}
        (hedef / f"{ad}.json").write_text(json.dumps(liste, indent=1), encoding="utf-8")
        print(f"{yol}: {len(veri_b) / 1048576:.1f} MB, {len(parcalar)} parça -> {hedef / (ad + '.json')}")


if __name__ == "__main__":
    main()
