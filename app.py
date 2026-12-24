import os
import base64
from flask import Flask, render_template, request, jsonify
from groq import Groq

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 25 * 1024 * 1024

API_KEY = os.environ.get("GROQ_API_KEY")
client = Groq(api_key=API_KEY)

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
                else:
                    metin = SISTEM_TALIMATI + "\n\nSoru: " + soru_metni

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
                    model="qwen/qwen3.8-27b",
                    messages=[{"role": "user", "content": icerik}],
                    temperature=0.1,
                    max_tokens=900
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
            model="qwen/qwen3.8-27b",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
            max_tokens=700
        )
        ikiz_metin = response.choices[0].message.content.replace("**", "").replace("###", "")
        return jsonify({"ikiz": ikiz_metin})
    except Exception as e:
        return jsonify({"hata": str(e)}), 500

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)