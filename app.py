import os
import base64
from flask import Flask, render_template, request, jsonify
from groq import Groq

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 25 * 1024 * 1024  # 25 MB limit

API_KEY = os.environ.get("GROQ_API_KEY")
client = Groq(api_key=API_KEY)

SISTEM_TALIMATI = """
Sen Türkiye'deki YKS ve LGS müfredatına hakim uzman bir sınav koçusun.
Sana gönderilen soruyu şu 3 net başlık altında yanıtla (gereksiz laf kalabalığı yapma):
1. 💡 İPUCU: Çözüme götüren ilk adımı veya formülü söyle (cevabı direkt verme).
2. ⚠️ DİKKAT TUZAĞI: Öğrencilerin bu soru tipinde en sık yaptığı hatayı 1 cümleyle uyar.
3. ✅ ADIM ADIM ÇÖZÜM: En kısa, pratik sınav taktiğiyle çöz ve doğru şıkkı/sonucu belirt.
"""

@app.route("/", methods=["GET", "POST"])
def index():
    cevap = None
    hata = None
    soru_metni = ""

    if request.method == "POST":
        soru_metni = request.form.get("soru", "").strip()
        soru_resmi = request.files.get("resim")
        resim_var = soru_resmi and soru_resmi.filename != ""

        if not soru_metni and not resim_var:
            hata = "Lütfen bir soru yazın veya fotoğraf yükleyin."
        else:
            try:
                icerik = [{"type": "text", "text": SISTEM_TALIMATI + "\n\nSoru: " + (soru_metni if soru_metni else "Görseldeki soruyu çöz.")}]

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
                    temperature=0.3
                )
                cevap = response.choices[0].message.content

            except Exception as e:
                hata = f"Bir sorun oluştu: {str(e)}"

    return render_template("index.html", cevap=cevap, hata=hata, son_soru=soru_metni)

@app.route("/ikiz-soru", methods=["POST"])
def ikiz_soru():
    try:
        veri = request.get_json()
        onceki_cozum = veri.get("cozum", "")
        prompt = f"Aşağıdaki çözülen sorunun kazanımına ve zorluk seviyesine birebir uygun, sayıları/kurgusu değiştirilmiş 1 adet YENİ (ikiz) soru yaz ve en altına kısa çözümünü ekle:\n\n{onceki_cozum}"
        
        response = client.chat.completions.create(
            model="qwen/qwen3.8-27b",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.5
        )
        return jsonify({"ikiz": response.choices[0].message.content})
    except Exception as e:
        return jsonify({"hata": str(e)}), 500

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)