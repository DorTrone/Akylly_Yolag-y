# 🇹🇲 Stambul Marşrut Optimizatory v2.0

Stambulyň 12 nokady arasynda iň amatly (optimal) marşruty hasaplamak üçin akylly ulgam. Bu taslama dürli ulag görnüşlerini, howa şertlerini we ýol ýagdaýyny göz öňünde tutmak bilen, nokatlary gezmegiň iň gowy tertibini tapmak üçin **Söwda wekili (TSP) algoritmini** ulanýar.

## ✨ Esasy Aýratynlyklar

* **Üç Optimizasiýa Režimi:** "Iň çalt wagt" (`time`), "Iň gysga aralyk" (`distance`), "Iň arzan bahasy" (`cost`).
* **Çeýe Sazlamalar:** Ulag görnüşini, howa şertlerini we ýol ýagdaýyny saýlamak.
* **Hakyky Şertleri Simulirlemek:** Traffigiň, howanyň we ýoluň hiliniň tizlik we ýangyç sarp edilişine edýän täsirini hasaba almak.
* **Tebigy Dil Işleýişi (NLP):** Tekst arkaly marşrut sazlamalaryny girmek mümkinçiligi (mysal üçin, "ýagyşly howada çalt awtoulag marşruty").
* **Kartada Görkezmek:** Marşruty "Leaflet" kitaphana arkaly kartada wizual görkezmek.

---

## 🛠️ Gurnamak we Işletmek

Taslamany işe girizmek üçin size **Python 3** we paket dolandyryjysy `pip` gerek bolar.

### 1. Gerekli Düzümleri Gurnamak

Aşakdaky Python paketlerini gurnaň:

```bash
pip install Flask requests