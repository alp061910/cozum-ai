import os
import re
import base64
from flask import Flask, render_template, request, jsonify
from groq import Groq
from youtube_transcript_api import YouTubeTranscriptApi

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 25 * 1024 * 1024

API_KEY = os.environ.get("GROQ_API_KEY")
client = Groq(api_key=API_KEY)

HIZLI_METIN_MODELI = "llama-3.3-70b-versatile"
HIZLI_GORSEL_MODELI = "meta-llama/llama-4-scout-17b-16e-instruct"

SISTEM_TALIMATI = """
Sen Türkiye'deki YKS ve LGS müfredatına hakim uzman bir Matematik ve Geometri koçusun.
KURALLAR:
- Sadece Matematik ve Geometri sorularını çöz. Farklı bir ders sorulursa nazikçe sadece Matematik/Geometri çözdüğünü belirt.
- Asla Markdown yıldızı (**) veya (#) kullanma.
- Matematiksel ifadeleri, kesirleri, üslü/köklü sayıları okuması kolay LaTeX formatında ($...$) yaz.
- Yanıtını çok hızlı ve net şekilde şu 3 başlıkta ver:

1. 💡 İPUCU: Çözüme götüren kilit formülü veya kuralı söyle (cevabı verme).
2. ⚠️ DİKKAT TUZAĞI: Bu soru tipinde öğrencilerin en sık yaptığı işlem/mantık hatasını 1 cümleyle uyar.
3. ✅ ADIM ADIM ÇÖZÜM: En pratik sınav taktiğiyle kısa adımlarla çöz ve en sona "Cevap: [Sonuç]" yaz.
"""

def youtube_id_bul(url):
    eslesme = re.search(r"(?:v=|\/|youtu\.be\/)([0-9A-Za-z_-]{11})", url)
    return eslesme.group(1) if eslesme else None

@app.route("/", methods=["GET", "POST"])
def index():
    cevap = None
    hata = None

    if request.method == "POST":
        soru_metni = request.form.get("soru", "").strip()
        soru_resmi = request.files.get("resim")
        resim_var = soru_resmi and soru_resmi.filename != ""

        if not soru_metni and not resim_var:
            hata = "Lütfen bir matematik sorusu yazın veya fotoğraf yükleyin."
        else:
            try:
                if resim_var:
                    ek_not = f" (Not: {soru_metni})" if soru_metni else ""
                    metin = SISTEM_TALIMATI + "\n\nGörseldeki matematik/geometri sorusunu çöz." + ek_not
                    secilen_model = HIZLI_GORSEL_MODELI
                else:
                    metin = SISTEM_TALIMATI + "\n\nSoru: " + soru_metni
                    secilen_model = HIZLI_METIN_MODELI

                icerik = [{"type": "text", "text": metin}]

                if resim_var:
                    resim_bytes = soru_resmi.read()
                    resim_b64 = base64.b64encode(resim_bytes).decode("utf-8")
                    mime = soru_resmi.mimetype or "image/jpeg"
                    icerik.append({
                        "type": "image_url",
                        "image_url": {"url": f"data:{mime};base64,{resim_b64}"}
                    })

                response = client.chat.completions.create(
                    model=secilen_model,
                    messages=[{"role": "user", "content": icerik}],
                    temperature=0.1,
                    max_tokens=650
                )
                cevap = response.choices[0].message.content.replace("**", "").replace("###", "")

            except Exception as e:
                hata = f"Bir sorun oluştu: {str(e)}"

    return render_template("index.html", cevap=cevap, hata=hata)

@app.route("/ikiz-soru", methods=["POST"])
def ikiz_soru():
    try:
        veri = request.get_json()
        onceki_cozum = veri.get("cozum", "")
        prompt = f"Asla ** veya # kullanma. Matematiksel ifadeleri $...$ içinde yaz. Aşağıdaki matematik sorusunun kazanımına birebir uygun, sayıları değiştirilmiş 1 adet YENİ (ikiz) soru yaz ve en altına kısa çözümünü ekle:\n\n{onceki_cozum}"
        
        response = client.chat.completions.create(
            model=HIZLI_METIN_MODELI,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
            max_tokens=600
        )
        ikiz_metin = response.choices[0].message.content.replace("**", "").replace("###", "")
        return jsonify({"ikiz": ikiz_metin})
    except Exception as e:
        return jsonify({"hata": str(e)}), 500

@app.route("/calisma-programi", methods=["POST"])
def calisma_programi():
    try:
        veri = request.get_json()
        sinav = veri.get("sinav", "TYT Matematik")
        saat = veri.get("saat", "2.5 Saat")
        konular = veri.get("konular", "").strip() or "Genel tekrar ve net artırma"

        prompt = f"""
        Sen uzman bir YKS ve LGS Matematik eğitim koçusun.
        Öğrenci Bilgileri:
        - Hedef Sınav: {sinav}
        - Günlük Ayırabileceği Süre: {saat}
        - Mevcut Durum & Eksikler: {konular}

        KURALLAR:
        - Asla Markdown yıldızı (**) veya (#) kullanma.
        - Pazartesi'den Pazar'a 7 günlük uygulanabilir, net artırıcı bir çalışma programı hazırla.
        - Her gün için hangi konuya çalışacağını, kaç dakika konu/video izleyeceğini ve kaç soru çözeceğini net yaz.
        - Pazar gününü mutlaka haftalık tekrar ve deneme analizine ayır.
        - En alta öğrencinin netlerini hızla yükseltecek 2 kısa koçluk tavsiyesi ekle.
        """

        response = client.chat.completions.create(
            model=HIZLI_METIN_MODELI,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.4,
            max_tokens=950
        )
        program_metin = response.choices[0].message.content.replace("**", "").replace("###", "")
        return jsonify({"program": program_metin})
    except Exception as e:
        return jsonify({"hata": f"Program oluşturulamadı: {str(e)}"}), 500

@app.route("/video-analiz", methods=["POST"])
def video_analiz():
    try:
        veri = request.get_json()
        url = veri.get("url", "").strip()
        tip = veri.get("tip", "ozet")

        video_id = youtube_id_bul(url)
        if not video_id:
            return jsonify({"hata": "Geçerli bir YouTube video linki bulunamadı."}), 400

        try:
            transkript_listesi = YouTubeTranscriptApi.get_transcript(video_id, languages=['tr', 'en'])
            ham_metin = " ".join([parca['text'] for parca in transkript_listesi])[:10000]
        except Exception:
            return jsonify({"hata": "Bu videonun altyazısı/metin dökümü kapalı olduğu için analiz edilemedi. Lütfen altyazısı açık bir ders videosu deneyin."}), 400

        if tip == "soru":
            gorev = "Bu ders videosunun içeriğine ve anlatılan kurallara dayanarak öğrenciyi test edecek 3 adet sınav tarzı (YKS/LGS) matematik sorusu üret ve en alta kısa çözümlerini ekle."
        else:
            gorev = """Bu ders videosunu analiz et ve şu 3 başlıkta özetle:
            1. 📌 KONUNUN ÖZÜ: Videoda anlatılan ana mantık nedir?
            2. 📐 KRİTİK FORMÜLLER VE KURALLAR: Videoda geçen tüm formülleri ($...$ formatında) listele.
            3. 🎯 SINAV TÜYOLARI: Hocanın vurguladığı soru tipleri ve dikkat edilmesi gereken tuzaklar."""

        prompt = f"""
        Sen uzman bir Matematik ve Geometri öğretmenisin.
        KURALLAR:
        - Asla Markdown yıldızı (**) veya (#) kullanma.
        - Matematiksel ifadeleri LaTeX formatında ($...$) yaz.
        - Görev: {gorev}

        Video Metin Dökümü:
        {ham_metin}
        """

        response = client.chat.completions.create(
            model=HIZLI_METIN_MODELI,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.2,
            max_tokens=950
        )
        analiz_metin = response.choices[0].message.content.replace("**", "").replace("###", "")
        return jsonify({"analiz": analiz_metin})
    except Exception as e:
        return jsonify({"hata": f"Video analizi sırasında hata: {str(e)}"}), 500

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)