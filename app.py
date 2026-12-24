import os
import base64
from flask import Flask, render_template, request, jsonify
from groq import Groq

app = Flask(__name__)

# Groq'tan aldığın gsk_... ile başlayan ücretsiz anahtarı buraya yapıştır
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
        mesaj_icerigi = [{"type": "text", "text": SISTEM_TALIMATI + "\n\nSoru: " + soru_metni}]
        model_adi = "llama-3.3-70b-versatile"

        if soru_resmi and soru_resmi.filename != "":
            try:
                resim_verisi = base64.b64encode(soru_resmi.read()).decode("utf-8")
                mime_tipi = soru_resmi.mimetype or "image/jpeg"
                mesaj_icerigi.append({
                    "type": "image_url",
                    "image_url": {"url": f"data:{mime_tipi};base64,{resim_verisi}"}
                })
                model_adi = "meta-llama/llama-4-scout-17b-16e-instruct"
            except Exception:
                hata = "Görsel okunamadı."

        if not soru_metni and (not soru_resmi or soru_resmi.filename == ""):
            hata = "Soru yaz veya fotoğraf çek."
        elif not hata:
            try:
                response = client.chat.completions.create(
                    model=model_adi,
                    messages=[{"role": "user", "content": mesaj_icerigi}]
                )
                cevap = response.choices[0].message.content
            except Exception as e:
                hata = f"Hata: {str(e)}"

    return render_template("index.html", cevap=cevap, hata=hata, son_soru=soru_metni)

@app.route("/benzer-soru", methods=["POST"])
def benzer_soru():
    data = request.json
    onceki_cozum = data.get("cozum", "")
    prompt = f"Aşağıdaki çözüme ve kazanıma birebir uygun, sayıları/senaryosu değiştirilmiş YENİ bir çoktan seçmeli (A,B,C,D,E) pratik sorusu yaz. Cevabı en alta gizli şekilde ekle:\n\n{onceki_cozum}"
    
    response = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[{"role": "user", "content": prompt}]
    )
    return jsonify({"yeni_soru": response.choices[0].message.content})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))