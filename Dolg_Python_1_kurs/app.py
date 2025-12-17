import os
import zipfile
from flask import Flask, render_template, request, send_file
import face_recognition
from PIL import Image
import pytesseract
import pandas as pd
import numpy as np
from datetime import datetime
import shutil
import re
from pdf2image import convert_from_path

# Настройка Tesseract OCR
pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'
tessdata_path = os.path.abspath('.')
os.environ['TESSDATA_PREFIX'] = tessdata_path

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = 'uploads'
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs('temp', exist_ok=True)


# Конвертация PDF в изображения или загрузка изображения
def process_image_file(filepath):
    if filepath.lower().endswith('.pdf'):
        poppler_path = r'C:\Users\pndln\Downloads\Release-25.12.0-0\poppler-25.12.0\Library\bin'
        return convert_from_path(filepath, dpi=300, poppler_path=poppler_path)
    img = Image.open(filepath)
    return [img.convert('RGB')] if img.mode != 'RGB' else [img]

# Обнаружение и извлечение лица из изображения
def detect_and_extract_face(image):
    image_array = np.array(image)
    face_locations = face_recognition.face_locations(image_array)
    if not face_locations:
        return None, None
    top, right, bottom, left = face_locations[0]
    padding = 20
    face_image = image_array[max(0, top-padding):min(image_array.shape[0], bottom+padding),
                             max(0, left-padding):min(image_array.shape[1], right+padding)]
    return Image.fromarray(face_image), face_locations[0]

# Извлечение текста из изображения с помощью OCR
def extract_text_from_image(image):
    if image.mode != 'RGB':
        image = image.convert('RGB')
    text = pytesseract.image_to_string(image, lang='rus', config='--oem 3 --psm 6')
    filtered = re.sub(r'[^А-Яа-яЁё0-9\s.,]', ' ', text).strip()
    filtered = re.sub(r'\s+', ' ', filtered)
    return filtered

# Извлечение ФИО из текста по маркерам 'фамилия', 'имя', 'отчество'
def parse_fio(text):
    if not text or not text.strip():
        return {'surname': '', 'name': '', 'patronymic': ''}
    
    text = re.sub(r'\s+', ' ', text).strip()
    words = text.split()
    surname = ''
    name = ''
    patronymic = ''
    
    excluded_words = {'имя', 'отчество', 'пол', 'дата', 'место', 'рождения', 'выдачи', 'гор', 'город', 
                     'муж', 'жен', 'мужской', 'женский', 'паспорт', 'выдан', 'код', 'подразделения',
                     'российская', 'федерация', 'отдел', 'внутренних', 'дел'}
    
    for i, word in enumerate(words):
        word_clean = word.strip('.,:;!?').lower()
        
        if word_clean == 'фамилия' and i + 1 < len(words):
            for j in range(i + 1, min(i + 6, len(words))):
                next_word = words[j].strip('.,:;!?')
                cleaned = re.sub(r'[^А-Яа-яЁё]', '', next_word)
                if cleaned and len(cleaned) >= 3 and cleaned.lower() not in excluded_words:
                    if next_word.isupper() or cleaned[0].isupper():
                        surname = cleaned.upper() if next_word.isupper() else cleaned.capitalize()
                        break
        
        elif word_clean == 'имя' and i + 1 < len(words):
            for j in range(i + 1, min(i + 6, len(words))):
                next_word = words[j].strip('.,:;!?')
                cleaned = re.sub(r'[^А-Яа-яЁё]', '', next_word)
                if cleaned and len(cleaned) >= 2 and cleaned.lower() not in excluded_words:
                    if next_word.isupper() or cleaned[0].isupper():
                        name = cleaned.upper() if next_word.isupper() else cleaned.capitalize()
                        break
        
        elif word_clean == 'отчество' and i + 1 < len(words):
            for j in range(i + 1, min(i + 6, len(words))):
                next_word = words[j].strip('.,:;!?')
                cleaned = re.sub(r'[^А-Яа-яЁё]', '', next_word)
                if cleaned and len(cleaned) >= 4 and cleaned.lower() not in excluded_words:
                    if next_word.isupper() or cleaned[0].isupper():
                        patronymic = cleaned.upper() if next_word.isupper() else cleaned.capitalize()
                        break
    
    if surname and name:
        return {'surname': surname, 'name': name, 'patronymic': patronymic}
    
    return {'surname': '', 'name': '', 'patronymic': ''}

@app.route('/')
def index():
    return render_template('index.html')

# Обработка загруженных файлов: поиск лиц, извлечение ФИО, создание таблицы и ZIP-архива
@app.route('/upload', methods=['POST'])
def upload_files():
    files = request.files.getlist('files[]')
    if not files:
        return "Нет файлов", 400
    
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    result_dir = os.path.join('temp', f'results_{timestamp}')
    faces_dir = os.path.join(result_dir, 'faces')
    os.makedirs(faces_dir, exist_ok=True)
    
    results = []
    for file in files:
        if not file.filename:
            continue
        filename = file.filename
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)
        images = process_image_file(filepath)
        if not images:
            results.append({'surname': '', 'name': '', 'patronymic': '', 'filename': filename, 'face_found': False})
            os.remove(filepath)
            continue
        
        face_found = False
        all_text = ""
        for idx, img in enumerate(images):
            face_image, _ = detect_and_extract_face(img)
            if face_image and not face_found:
                face_filename = f"face_{filename.rsplit('.', 1)[0]}_page{idx+1}.jpg" if len(images) > 1 else f"face_{filename}"
                face_image.save(os.path.join(faces_dir, face_filename))
                face_found = True
            all_text += " " + extract_text_from_image(img)
        
        fio = parse_fio(all_text)
        results.append({'surname': fio['surname'], 'name': fio['name'], 'patronymic': fio['patronymic'], 'filename': filename, 'face_found': face_found})
        os.remove(filepath)
    
    if not results:
        return "Не удалось обработать", 400
    
    df = pd.DataFrame(results)
    df = df[['surname', 'name', 'patronymic', 'filename']]
    df.columns = ['Фамилия', 'Имя', 'Отчество', 'Название файла с фото']
    
    xlsx_path = os.path.join(result_dir, 'results.xlsx')
    df.to_excel(xlsx_path, index=False)
    
    zip_path = os.path.join('temp', f'results_{timestamp}.zip')
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
        for root, dirs, files_list in os.walk(faces_dir):
            for f in files_list:
                zipf.write(os.path.join(root, f), os.path.join('faces', f))
        zipf.write(xlsx_path, 'results.xlsx')
    
    shutil.rmtree(result_dir)
    return send_file(zip_path, mimetype='application/zip', as_attachment=True, download_name=f'results_{timestamp}.zip')

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
