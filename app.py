from flask import Flask, request

app = Flask(__name__)

# Komutları ve sonuçları geçici olarak hafızada tutan "Posta Kutusu"
data_storage = {"cmd": "BEKLE", "output": ""}

@app.route('/set_command', methods=['POST'])
def set_command():
    # Yönetici panelinden gelen komutu al ve hafızaya yaz
    data_storage["cmd"] = request.form.get("cmd")
    return "Komut Kaydedildi"

@app.route('/get_command', methods=['GET'])
def get_command():
    # İzlenen bilgisayar buraya bağlanıp komut var mı diye bakar
    return data_storage["cmd"]

@app.route('/send_result', methods=['POST'])
def send_result():
    # İzlenen bilgisayardan gelen CMD sonucunu al ve hafızaya yaz
    data_storage["output"] = request.form.get("output")
    return "Sonuç Kaydedildi"

@app.route('/get_result', methods=['GET'])
def get_result():
    # Yönetici paneli buraya bağlanıp sonucun gelip gelmediğine bakar
    return data_storage["output"]

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)