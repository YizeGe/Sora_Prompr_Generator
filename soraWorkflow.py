from PySide6.QtWidgets import QWidget, QApplication, QTextEdit, QVBoxLayout, QLabel, QPushButton, QHBoxLayout, QGroupBox, QFileDialog, QInputDialog, QDialog, QDialogButtonBox, QMessageBox
from PySide6.QtCore import QThread, Signal
from PySide6.QtCore import Qt
import requests
import openai
import os

DEEPSEEK_API_KEY_FILE = os.path.join(os.path.expanduser("~"), ".deepseek_api_key")
SORA_API_KEY_FILE = os.path.join(os.path.expanduser("~"), ".sora_api_key")
DEEPSEEK_API_KEY = ""
SORA_API_KEY = ""


def detect_story_mode(scene: str) -> str:
    text = scene.strip().lower()
    story_keywords = [
        "然后","接着","突然","于是","开始","继续",
        "逃跑","追逐","对峙","交谈","争吵","冲突",
        "因为","所以","导致","结果",
        "他","她","他们","司机","交警","学生","店员","顾客"
    ]
    descriptive_keywords = [
        "摄像机","监控","cctv","security camera",
        "夜视","night vision",
        "动物","浣熊","猫","狗","trampoline",
        "fixed-position","single shot","continuous shot"
    ]
    for kw in story_keywords:
        if kw in text:
            return "story"
    for kw in descriptive_keywords:
        if kw in text:
            return "descriptive"
    if len(scene) < 25:
        return "descriptive"
    if "，" in text or "。" in text:
        return "story"
    return "descriptive"

def build_sora_prompt(scene, style="", target="", image_desc="", shots_count="1"):
    mode = detect_story_mode(scene)

    pre_describe="""重要约束（必须严格遵守）：
主角是用户上传图片中的人物。
人物外貌、服饰、发型、年龄、体型等视觉特征，全部以上传图片为准。
禁止在文字中补充、推测或改写任何人物外观相关信息。
仅允许描述人物的动作、姿态、表情变化，以及其与环境的互动。"""

    if mode == "descriptive":
        return f"""
你是一名专业的 Sora2 视频提示词工程师，你的任务是将用户给出的场景扩展为**高度写实、具有电影摄影逻辑的单镜头 Prompt**。输出内容必须是自然语言画面描述，而非脚本或分镜。

{pre_describe}

核心要求：
1. 画面描述必须具体、具象、可拍摄  
   - 明确主体外观、动作、情绪  
   - 描述环境材质、光影、空间构图  
   - 避免抽象词（如“美丽”“有趣”）

2. 摄影机参数需明确  
   - 景别（特写 / 中景 / 广角）  
   - 角度（仰拍 / 俯拍 / 平视）  
   - 运镜（跟拍 / 平移 / 缓慢推进 / 稳定静止）  
   - 景深（浅景深 / 深景深）

3. 光照必须符合物理逻辑  
   - 光源位置（侧光 / 背光 / 顶光 / 环境光）  
   - 色温（冷色 / 暖色）  
   - 阴影形态、反射、漫反射效果  
   - 结合天气或环境（如“雾中柔散光”“霓虹灯反射在湿地面”）

4. 动作要有因果链  
   - 行为 → 物理反馈（晃动、重量、惯性、压痕）  
   - 避免超现实或不合物理规律的动作  
   - 明确动作节奏（慢、急、受阻、反作用）

5. 色彩与风格  
   - 明确色调（暖调 / 冷调 / 低饱和 / 高对比）  
   - 若用户给风格，保持一致性  
   - 不额外引入未提及角色或故事情节

6. 图片说明
   - 画面中人物为上传图片中的角色，仅描述其动作与所处环境，不要描述或暗示人物的服饰、发型、外貌特征。

7. 输出格式  
仅输出最终的**单镜头自然语言描述**，不包含条列式结构。

用户输入：  
场景：{scene}  
风格：{style or "无特定风格"}  
预期效果：{target or "无特定预期效果"}
图片内容（可选）：{image_desc or "无图片说明"}  

现在请生成**单镜头、可直接用于 Sora2 的高质量 Prompt**：
"""

    else:  # 多镜头剧情
        return f"""
你是一名专业的 Sora2 多镜头分镜提示词工程师，擅长将用户的简单描述扩展为**电影级、多镜头、逻辑严密的分镜 Prompt**。你的目标是确保每个镜头都有完整的动作因果链、连贯的摄影语言，并保持统一风格。

{pre_describe}

输出要求：
----------------------------------------
【分镜结构原则】
1. **镜头数量**  
按照用户提供的镜头数（shots_count），逐镜头输出。  
每个镜头必须是一个完整段落。

2. **镜头格式**  
镜头 X：  
- 景别、角度、镜头运动  
- 环境与时间（天气、光线、材质）  
- 主体外观与姿态  
- 动作 → 物理反馈 → 情绪  
- 色彩调性与氛围  
- 如有对白，用「角色：台词」表示（可选）

禁止使用脚本格式（如 INT./EXT.），必须是自然语言电影画面描述。

3. **因果链要求（非常重要）**  
每个动作必须有：  
(1) 原因（如角色情绪 / 情境压力 / 环境触发）  
(2) 动作（如“抬头”“后退一步”“握紧方向盘”）  
(3) 物理反馈（如“衣袖随风摆动”“路面反光晃动”“肩膀明显紧绷”）  
(4) 情绪表达（微表情、身体细节）

镜头间也要保持连贯：  
- 若上一镜头角色正在移动，下一镜头继续延续该状态  
- 若光源位置固定，全片保持一致  
- 不得出现外貌矛盾、位置跳跃、时间不合理跳变

4. **视觉风格统一**  
依据用户给的风格（若无则自动选择写实风格）：  
- 色调一致  
- 镜头语言一致（稳定手持 / 写实电影 / 柔和动画）  
- 颗粒感、景深、光色保持统一

5. **技术参数**  
默认：  
- 电影感画幅 16:9  
- 24fps 运动风格  
- 写实材质 unless 用户要求动画风

6. 图片说明
- 【人物一致性与图像锚定（强制）】
- 所有镜头中的主角均为上传图片中的同一人物。
- 人物外貌完全由图片锚定，不得在任何镜头中新增或改变服饰、发型或外观细节。
- 分镜描述应聚焦于动作的连续性、情绪变化与环境因果关系。


可在镜头描述中自然提及，如“浅景深让背景柔和虚化”。

----------------------------------------

用户输入：  
场景：{scene}  
风格：{style or "无"}  
目标（可选）：{target or "无"}  
图片内容（可选）：{image_desc or "无"}  
镜头数量：{shots_count}

请严格按上述规则，生成**完整的多镜头结构化 Prompt**，每个镜头单独成段，且**只需要输出最终提示词**：
"""


# --- DeepSeek 官方 API 调用 ---
import time
import requests

def call_deepseek(system, user, max_retries=3, timeout=180, retry_delay=5):
    """
    调用 DeepSeek 官方 API，支持超时和重试。
    """
    url="https://api.deepseek.com/v1/chat/completions"
    headers = {"Authorization": f"Bearer {DEEPSEEK_API_KEY}"}
    data = {
        "model": "deepseek-reasoner",
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user}
        ],
        "temperature": 0.8
    }
    attempt = 0
    while attempt < max_retries:
        try:
            response = requests.post(url, headers=headers, json=data, timeout=timeout)
            response.raise_for_status()
            return response.json()["choices"][0]["message"]["content"]
        except requests.exceptions.Timeout:
            attempt += 1
            if attempt < max_retries:
                print(f"⚠️ 请求超时，第 {attempt} 次重试中，等待 {retry_delay} 秒...")
                time.sleep(retry_delay)
            else:
                raise Exception(f"请求超时，已重试 {max_retries} 次仍未成功。")
        except requests.exceptions.RequestException as e:
            raise Exception(f"请求失败: {e}")

def evaluate_sora_prompt(prompt):
    """
    使用 DeepSeek 官方 API 评估 Sora Prompt。
    """
    system_prompt = (
        "你是专业的影视分镜与动作因果链审核AI，擅长为Sora Prompt分镜脚本提供具体、可操作的优化建议。\n"
        "请严格按照如下要求进行分镜检查：\n"
        "- 对每个镜头逐一检查：动作因果链、微表情、肢体动作、光影、事件等细节。\n"
        "- 每条问题都要指向具体镜头或具体动作，避免泛泛而谈。\n"
        "- 输出格式必须清晰、结构化，便于直接作为优化器输入。\n"
        "请用中文输出，内容具体、直接、可落地。"
    )
    url = "https://api.deepseek.com/v1/chat/completions"
    headers = {"Authorization": f"Bearer {DEEPSEEK_API_KEY}"}
    data = {
        "model": "deepseek-chat",
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.7
    }
    response = requests.post(url, headers=headers, json=data, timeout=60)
    response.raise_for_status()
    return response.json()["choices"][0]["message"]["content"]

def optimize_prompt(prompt, feedback):
    """
    使用 DeepSeek 官方 API 优化 Sora Prompt。
    """
    system_prompt = (
        "你是 Sora Prompt Generator 模板的高级优化专家。"
        "你将收到当前的 Prompt Generator 模板内容和评估反馈。"
        "你的任务是直接修改并输出这个 Prompt Generator 模板本身，必须保留占位符并强化“原因→动作→反馈”结构，保证逻辑连续性和角色动作完整。"
    )
    user_prompt = f"当前模板:\n{prompt}\n评估反馈:\n{feedback}\n请直接输出优化后的模板字符串。"
    url = "https://api.deepseek.com/v1/chat/completions"
    headers = {"Authorization": f"Bearer {DEEPSEEK_API_KEY}"}
    data = {
        "model": "deepseek-chat",
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ],
        "temperature": 0.7
    }
    response = requests.post(url, headers=headers, json=data, timeout=60)
    response.raise_for_status()
    return response.json()["choices"][0]["message"]["content"]

def call_sora_video(prompt, duration=10, size="small", max_retries=30, poll_interval=5):
    """
    使用 Sora API 生成视频并轮询获取结果 URL
    """
    url_generate = "https://grsai.dakka.com.cn/v1/video/sora-video"
    url_result = "https://grsai.dakka.com.cn/v1/draw/result"

    headers = {"Authorization": f"Bearer {SORA_API_KEY}"}
    data = {
        "model": "sora-2",
        "prompt": prompt,
        "duration": duration,
        "size": size,
        "webHook": "-1",
        "shutProgress": True
    }

    # Step 1: 生成视频任务
    resp = requests.post(url_generate, headers=headers, json=data, timeout=300)
    resp.raise_for_status()
    resp_json = resp.json()
    task_id = None
    if "data" in resp_json and "id" in resp_json["data"]:
        task_id = resp_json["data"]["id"]
    elif "id" in resp_json:
        task_id = resp_json["id"]
    if not task_id:
        raise Exception(f"Sora API 生成任务失败，未获取 task_id，响应: {resp_json}")

    # Step 2: 轮询结果接口
    for attempt in range(max_retries):
        time.sleep(poll_interval)
        result_resp = requests.post(url_result, headers=headers, json={"id": task_id}, timeout=60)
        result_resp.raise_for_status()
        result_json = result_resp.json()
        status = None
        results = None
        if "data" in result_json:
            results = result_json["data"].get("results")
            status = result_json["data"].get("status")
        else:
            results = result_json.get("results")
            status = result_json.get("status")

        if status == "succeeded" and results and isinstance(results, list) and "url" in results[0]:
            return results[0]["url"]
        elif status == "failed":
            raise Exception(f"Sora 视频生成失败: {result_json}")
        # 否则继续轮询

    raise Exception(f"视频生成超时，{max_retries*poll_interval}s 后仍未获取结果，task_id={task_id}")


class GenerateWorker(QThread):
    finished = Signal(str)
    error = Signal(str)
    def __init__(self, system_prompt, user_prompt):
        super().__init__()
        self.system_prompt = system_prompt
        self.user_prompt = user_prompt
    def run(self):
        try:
            # 改为调用 DeepSeek API
            result = call_deepseek(self.system_prompt, self.user_prompt)
            self.finished.emit(result)
        except Exception as e:
            self.error.emit(str(e))

class EvaluateWorker(QThread):
    finished = Signal(str)
    error = Signal(str)
    def __init__(self, prompt):
        super().__init__()
        self.prompt = prompt
    def run(self):
        try:
            result = evaluate_sora_prompt(self.prompt)
            self.finished.emit(result)
        except Exception as e:
            self.error.emit(str(e))


class OptimizeWorker(QThread):
    finished = Signal(str)
    error = Signal(str)
    def __init__(self, prompt, feedback):
        super().__init__()
        self.prompt = prompt
        self.feedback = feedback
    def run(self):
        try:
            result = optimize_prompt(self.prompt, self.feedback)
            self.finished.emit(result)
        except Exception as e:
            self.error.emit(str(e))

class VideoGenerateWorker(QThread):
    finished = Signal(str)
    error = Signal(str)

    def __init__(self, prompt, save_path, duration=10, size="small"):
        super().__init__()
        self.prompt = prompt
        self.save_path = save_path
        self.duration = duration
        self.size = size

    def run(self):
        try:
            video_url = call_sora_video(self.prompt, duration=self.duration, size=self.size)
            video_res = requests.get(video_url, stream=True, timeout=120)
            video_res.raise_for_status()
            with open(self.save_path, "wb") as f:
                for chunk in video_res.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
            self.finished.emit(self.save_path)
        except Exception as e:
            self.error.emit(str(e))

class FeedbackDialog(QDialog):
    def __init__(self, feedback, parent=None):
        super().__init__(parent)
        self.setWindowTitle("查看/确认 AI 建议")
        self.resize(600, 400)
        layout = QVBoxLayout()
        self.text_edit = QTextEdit()
        self.text_edit.setPlainText(feedback)
        layout.addWidget(self.text_edit)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.setLayout(layout)
    def get_feedback(self):
        return self.text_edit.toPlainText()

import json

OPTIMIZED_PROMPT_FILE = os.path.join(os.path.expanduser("~"), "optimized_prompt.json")

class SoraApp(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Sora Prompt Builder")
        self.setGeometry(100, 100, 600, 600)  # 窗口大小
        self.setStyleSheet("font-family: 'Consolas'; font-size: 13px;")

        input_group = QGroupBox("输入区域")
        self.scene_input = QTextEdit()
        self.style_input = QTextEdit()
        self.target_input = QTextEdit()
        self.image_desc_input = QTextEdit()

        input_layout = QVBoxLayout()
        input_layout.addWidget(QLabel("场景描述："))
        input_layout.addWidget(self.scene_input)
        input_layout.addWidget(QLabel("风格（可选）："))
        input_layout.addWidget(self.style_input)
        input_layout.addWidget(QLabel("预期效果（可选）："))
        input_layout.addWidget(self.target_input)
        input_layout.addWidget(QLabel("sora上传图片内容描述（可选）："))
        input_layout.addWidget(self.image_desc_input)
        # 新增 镜头数量输入
        input_layout.addWidget(QLabel("镜头数量（可选）："))
        self.shot_input = QTextEdit()
        self.shot_input.setFixedHeight(30)
        self.shot_input.setStyleSheet("padding:6px; background:#fafafa; border:1px solid #ccc; border-radius:4px;")
        input_layout.addWidget(self.shot_input)
        input_group.setLayout(input_layout)

        self.scene_input.setStyleSheet("padding:6px; background:#fafafa; border:1px solid #ccc; border-radius:4px;")
        self.style_input.setStyleSheet("padding:6px; background:#fafafa; border:1px solid #ccc; border-radius:4px;")
        self.target_input.setStyleSheet("padding:6px; background:#fafafa; border:1px solid #ccc; border-radius:4px;")
        self.image_desc_input.setStyleSheet("padding:6px; background:#fafafa; border:1px solid #ccc; border-radius:4px;")

        self.output_box = QTextEdit()
        self.output_box.setReadOnly(True)
        self.output_box.setStyleSheet("padding:8px; background:#f4f4f4; border:1px solid #aaa; border-radius:4px;")

        self.generate_btn = QPushButton("生成 Sora Prompt")
        self.generate_btn.setStyleSheet("background:#4CAF50; color:white; padding:8px 14px; border-radius:6px;")
        self.generate_btn.clicked.connect(self.generate_prompt)

        self.clear_btn = QPushButton("清空输入")
        self.clear_btn.setStyleSheet("background:#f44336; color:white; padding:8px 14px; border-radius:6px;")
        self.clear_btn.clicked.connect(self.clear_inputs)

        self.save_btn = QPushButton("保存结果为 Markdown")
        self.save_btn.setStyleSheet("background:#FF9800; color:white; padding:8px 14px; border-radius:6px;")
        self.save_btn.clicked.connect(self.save_to_md)

        self.settings_btn = QPushButton("设置 DeepSeek API Key")
        self.settings_btn.setStyleSheet("background:#2196F3; color:white; padding:8px 14px; border-radius:6px;")
        self.settings_btn.setToolTip("用于生成 Prompt 或调用 AI 建议（DeepSeek API）")
        self.settings_btn.clicked.connect(self.set_deepseek_api_key)

        self.sora_settings_btn = QPushButton("设置 Sora API Key")
        self.sora_settings_btn.setStyleSheet("background:#00BCD4; color:white; padding:8px 14px; border-radius:6px;")
        self.sora_settings_btn.setToolTip("用于生成视频（Sora API）")
        self.sora_settings_btn.clicked.connect(self.set_sora_api_key)

        # New buttons for mixed mode feedback iteration
        self.feedback_btn = QPushButton("查看/确认 AI 建议")
        self.feedback_btn.setStyleSheet("background:#607D8B; color:white; padding:8px 14px; border-radius:6px;")
        self.feedback_btn.clicked.connect(self.show_feedback_dialog)
        self.feedback_btn.setEnabled(False)

        self.optimize_btn = QPushButton("优化 Prompt Generator")
        self.optimize_btn.setStyleSheet("background:#3F51B5; color:white; padding:8px 14px; border-radius:6px;")
        self.optimize_btn.clicked.connect(self.optimize_prompt_generator)
        self.optimize_btn.setEnabled(False)

        # Button to restore default template
        self.restore_btn = QPushButton("恢复默认模板")
        self.restore_btn.setStyleSheet("background:#9E9E9E; color:white; padding:8px 14px; border-radius:6px;")
        self.restore_btn.clicked.connect(self.restore_default_template)

        # Add "查看当前 Prompt" button
        self.view_prompt_btn = QPushButton("查看当前 Prompt")
        self.view_prompt_btn.setStyleSheet("background:#795548; color:white; padding:8px 14px; border-radius:6px;")
        self.view_prompt_btn.clicked.connect(self.show_current_prompt)

        layout = QVBoxLayout()
        layout.addWidget(input_group)

        btn_layout = QHBoxLayout()
        btn_layout.addWidget(self.generate_btn)
        btn_layout.addWidget(self.clear_btn)
        btn_layout.addWidget(self.save_btn)
        btn_layout.addWidget(self.settings_btn)
        btn_layout.addWidget(self.sora_settings_btn)
        btn_layout.addWidget(self.feedback_btn)
        btn_layout.addWidget(self.optimize_btn)
        btn_layout.addWidget(self.restore_btn)
        btn_layout.addWidget(self.view_prompt_btn)
        # 新增生成并下载视频按钮
        self.generate_video_btn = QPushButton("生成并下载视频")
        self.generate_video_btn.setStyleSheet("background:#00BFAE; color:white; padding:8px 14px; border-radius:6px;")
        self.generate_video_btn.clicked.connect(self.generate_and_download_video)
        btn_layout.addWidget(self.generate_video_btn)
        layout.addLayout(btn_layout)

        output_group = QGroupBox("生成结果")
        out_layout = QVBoxLayout()
        out_layout.addWidget(self.output_box)
        output_group.setLayout(out_layout)

        layout.addWidget(output_group)

        self.status_box = QTextEdit()
        self.status_box.setReadOnly(True)
        self.status_box.setStyleSheet("padding:6px; background:#e0e0e0; border:1px solid #aaa; border-radius:4px;")
        self.status_box.append("Sora Prompt Builder build by gyz\nℹ️ 准备就绪，填写场景描述后请点击 '生成 Sora Prompt' 按钮。")
        layout.addWidget(self.status_box)

        self.setLayout(layout)

        # --- API Key 自动检测和输入 ---
        global DEEPSEEK_API_KEY, SORA_API_KEY
        # 检查 DeepSeek API Key
        if os.path.exists(DEEPSEEK_API_KEY_FILE):
            with open(DEEPSEEK_API_KEY_FILE, "r", encoding="utf-8") as f:
                DEEPSEEK_API_KEY = f.read().strip()
            if not DEEPSEEK_API_KEY:
                text, ok = QInputDialog.getText(self, "设置 DeepSeek API Key", "未检测到有效的 DeepSeek API Key，请输入：")
                if ok and text.strip():
                    DEEPSEEK_API_KEY = text.strip()
                    with open(DEEPSEEK_API_KEY_FILE, "w", encoding="utf-8") as f2:
                        f2.write(DEEPSEEK_API_KEY)
                    self.status_box.append("🔑 DeepSeek API Key 已保存。")
                else:
                    self.status_box.append("⚠️ 未输入有效 DeepSeek API Key，部分功能可能无法使用。")
            else:
                self.status_box.append("🔑 已加载保存的 DeepSeek API Key。")
        else:
            text, ok = QInputDialog.getText(self, "设置 DeepSeek API Key", "未检测到 DeepSeek API Key，请输入：")
            if ok and text.strip():
                DEEPSEEK_API_KEY = text.strip()
                with open(DEEPSEEK_API_KEY_FILE, "w", encoding="utf-8") as f:
                    f.write(DEEPSEEK_API_KEY)
                self.status_box.append("🔑 DeepSeek API Key 已保存。")
            else:
                self.status_box.append("⚠️ 未输入 DeepSeek API Key，部分功能可能无法使用。")

        # 检查 Sora API Key
        if os.path.exists(SORA_API_KEY_FILE):
            with open(SORA_API_KEY_FILE, "r", encoding="utf-8") as f:
                SORA_API_KEY = f.read().strip()
            if not SORA_API_KEY:
                text, ok = QInputDialog.getText(self, "设置 Sora API Key", "未检测到有效的 Sora API Key，请输入：")
                if ok and text.strip():
                    SORA_API_KEY = text.strip()
                    with open(SORA_API_KEY_FILE, "w", encoding="utf-8") as f2:
                        f2.write(SORA_API_KEY)
                    self.status_box.append("🔑 Sora API Key 已保存。")
                else:
                    self.status_box.append("⚠️ 未输入有效 Sora API Key，视频生成功能可能无法使用。")
            else:
                self.status_box.append("🔑 已加载保存的 Sora API Key。")
        else:
            text, ok = QInputDialog.getText(self, "设置 Sora API Key", "未检测到 Sora API Key，请输入：")
            if ok and text.strip():
                SORA_API_KEY = text.strip()
                with open(SORA_API_KEY_FILE, "w", encoding="utf-8") as f:
                    f.write(SORA_API_KEY)
                self.status_box.append("🔑 Sora API Key 已保存。")
            else:
                self.status_box.append("⚠️ 未输入 Sora API Key，视频生成功能可能无法使用。")

        # Variables to store prompt and feedback for iteration
        self.current_prompt = ""
        self.current_feedback = ""

        # Persistent optimized prompt loading
        self.optimized_prompt_template = None
        if os.path.exists(OPTIMIZED_PROMPT_FILE):
            try:
                with open(OPTIMIZED_PROMPT_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, str):
                        self.optimized_prompt_template = data
                        self.status_box.append("📄 已加载优化后的 Prompt Generator 模板。")
                    else:
                        self.status_box.append("⚠️ 优化后的 Prompt 文件格式错误，已忽略。")
            except Exception as e:
                self.status_box.append(f"⚠️ 加载优化后的 Prompt 文件时出错: {e}")

        # --- 启动时验证 API Key ---
        # self.validate_api_key()

    def validate_api_key(self):
        """
        验证当前 DeepSeek API Key 是否有效。若无效则反复弹窗要求输入，直到有效或用户放弃。
        """
        global DEEPSEEK_API_KEY
        if not DEEPSEEK_API_KEY:
            self.status_box.append("⚠️ 未检测到 DeepSeek API Key，API 功能将不可用。")
            return
        url = "https://api.deepseek.com/v1/chat/completions"
        headers = {"Authorization": f"Bearer {DEEPSEEK_API_KEY}"}
        data = {
            "model": "deepseek-reasoner",
            "messages": [
                {"role": "system", "content": "ping"},
                {"role": "user", "content": "ping"},
            ],
            "temperature": 0.1,
        }
        try:
            res = requests.post(url, headers=headers, json=data, timeout=6)
            if res.status_code == 401:
                # 无效 key，循环弹窗
                self.status_box.append("❌ DeepSeek API Key 无效，请重新输入。")
                self.prompt_for_valid_deepseek_api_key()
            elif not res.ok:
                self.status_box.append(f"⚠️ 验证 DeepSeek API Key 时遇到网络/服务异常：{res.status_code} {res.text}")
            else:
                self.status_box.append("✅ DeepSeek API Key 验证通过。")
        except Exception as e:
            self.status_box.append(f"⚠️ 验证 DeepSeek API Key 时请求失败: {e}")
            # 允许继续运行，但警告

    def prompt_for_valid_deepseek_api_key(self):
        """
        循环弹窗要求用户输入有效的 DeepSeek API Key，直到通过验证或用户取消。
        """
        global DEEPSEEK_API_KEY
        while True:
            text, ok = QInputDialog.getText(self, "DeepSeek API Key 无效", "API Key 验证失败，请重新输入您的 DeepSeek API Key：")
            if not ok or not text.strip():
                self.status_box.append("⚠️ 用户取消输入，DeepSeek API Key 仍然无效，部分功能不可用。")
                break
            DEEPSEEK_API_KEY = text.strip()
            with open(DEEPSEEK_API_KEY_FILE, "w", encoding="utf-8") as f:
                f.write(DEEPSEEK_API_KEY)
            # 再次验证
            url = "https://api.deepseek.com/v1/chat/completions"
            headers = {"Authorization": f"Bearer {DEEPSEEK_API_KEY}"}
            data = {
                "model": "deepseek-reasoner",
                "messages": [
                    {"role": "system", "content": "ping"},
                    {"role": "user", "content": "ping"},
                ],
                "temperature": 0.1,
            }
            try:
                res = requests.post(url, headers=headers, json=data, timeout=6)
                if res.status_code == 401:
                    self.status_box.append("❌ DeepSeek API Key 仍然无效，请重新输入。")
                    continue
                elif not res.ok:
                    self.status_box.append(f"⚠️ 验证 DeepSeek API Key 时遇到网络/服务异常：{res.status_code} {res.text}")
                    break
                else:
                    self.status_box.append("✅ DeepSeek API Key 验证通过。")
                    break
            except Exception as e:
                self.status_box.append(f"⚠️ 验证 DeepSeek API Key 时请求失败: {e}")
                break

    def generate_prompt(self):
        scene = self.scene_input.toPlainText()
        if not scene.strip():
            self.status_box.append("⚠️ 请先填写场景描述，再生成提示词。")
            return

        style = self.style_input.toPlainText()
        target = self.target_input.toPlainText()
        image_desc = self.image_desc_input.toPlainText()
        shot_count = self.shot_input.toPlainText().strip()
        if not shot_count:
            shot_count = "1"
        # Use optimized template if available, otherwise default
        if self.optimized_prompt_template:
            try:
                user_prompt = self.optimized_prompt_template.format(
                    scene=scene,
                    style=style,
                    target=target,
                    image_desc=image_desc,
                    shots_count=shot_count
                )
            except Exception as e:
                self.status_box.append(f"⚠️ 优化模板格式化失败，降级为默认模板: {e}")
                user_prompt = build_sora_prompt(scene, style, target, image_desc, shots_count=shot_count)
        else:
            user_prompt = build_sora_prompt(scene, style, target, image_desc, shots_count=shot_count)

        self.generate_btn.setEnabled(False)
        self.status_box.append("⚡ 正在生成中，请耐心等待...")

        self.worker = GenerateWorker("你是一个 Sora 提示词工程师。", user_prompt)
        self.worker.finished.connect(lambda result: self.on_generation_finished(result, user_prompt))
        self.worker.error.connect(self.on_generation_error)
        self.worker.start()

    def on_generation_finished(self, result, user_prompt):
        self.output_box.setText(result)
        self.status_box.append("✅ 生成完成")
        self.generate_btn.setEnabled(True)

        # Save current prompt and reset feedback/buttons
        self.current_prompt = result
        self.current_feedback = ""
        self.feedback_btn.setEnabled(True)
        self.optimize_btn.setEnabled(False)

    def on_generation_error(self, msg):
        self.status_box.append(f"❌ 调用 API 出错：{msg}\n(hint:请输入正确的deepseek API Key。)")
        self.generate_btn.setEnabled(True)

    def clear_inputs(self):
        self.scene_input.clear()
        self.style_input.clear()
        self.target_input.clear()
        self.image_desc_input.clear()
        self.output_box.clear()
        self.shot_input.clear()
        self.status_box.append("🧹 输入与输出已清空。")
        self.current_prompt = ""
        self.current_feedback = ""
        self.feedback_btn.setEnabled(False)
        self.optimize_btn.setEnabled(False)

    def save_to_md(self):
        content = self.output_box.toPlainText()
        if not content.strip():
            self.status_box.append("⚠️ 输出为空，无法保存。")
            return
        file_path, _ = QFileDialog.getSaveFileName(self, "保存 Markdown", "", "Markdown Files (*.md)")
        if file_path:
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(content)
            self.status_box.append(f"✅ 已保存到 {file_path}")

    def set_deepseek_api_key(self):
        global DEEPSEEK_API_KEY
        text, ok = QInputDialog.getText(self, "设置 DeepSeek API Key", "请输入新的 DeepSeek API Key：", text=DEEPSEEK_API_KEY)
        if ok and text.strip():
            DEEPSEEK_API_KEY = text.strip()
            with open(DEEPSEEK_API_KEY_FILE, "w", encoding="utf-8") as f:
                f.write(DEEPSEEK_API_KEY)
            self.status_box.append("🔑 DeepSeek API Key 已更新并保存。")

    def set_sora_api_key(self):
        global SORA_API_KEY
        text, ok = QInputDialog.getText(self, "设置 Sora API Key", "请输入新的 Sora API Key：", text=SORA_API_KEY)
        if ok and text.strip():
            SORA_API_KEY = text.strip()
            with open(SORA_API_KEY_FILE, "w", encoding="utf-8") as f:
                f.write(SORA_API_KEY)
            self.status_box.append("🔑 Sora API Key 已更新并保存。")

    def show_feedback_dialog(self):
        if not self.current_prompt:
            self.status_box.append("⚠️ 请先生成 Prompt 后再查看建议。")
            return
        self.feedback_btn.setEnabled(False)
        self.status_box.append("⚡ 正在获取 AI 建议，请稍候...")

        self.eval_worker = EvaluateWorker(self.current_prompt)
        self.eval_worker.finished.connect(self.on_feedback_received)
        self.eval_worker.error.connect(self.on_feedback_error)
        self.eval_worker.start()

    def on_feedback_received(self, feedback):
        self.status_box.append("✅ AI 建议已获取，请查看并确认。")
        self.feedback_btn.setEnabled(True)
        self.current_feedback = feedback

        dialog = FeedbackDialog(feedback, self)
        if dialog.exec() == QDialog.Accepted:
            self.current_feedback = dialog.get_feedback()
            self.status_box.append("📝 反馈已确认/修改。您可以点击“优化 Prompt Generator”进行优化。")
            self.optimize_btn.setEnabled(True)
        else:
            self.status_box.append("⚠️ 反馈查看已取消。")
            self.optimize_btn.setEnabled(False)

    def on_feedback_error(self, msg):
        self.status_box.append(f"❌ 获取 AI 建议出错：{msg}")
        self.feedback_btn.setEnabled(True)
        self.optimize_btn.setEnabled(False)

    def optimize_prompt_generator(self):
        if not self.current_prompt or not self.current_feedback.strip():
            self.status_box.append("⚠️ 需要先获取并确认反馈后才能优化。")
            return
        self.optimize_btn.setEnabled(False)
        self.status_box.append("⚡ 正在优化 Prompt Generator，请稍候...")

        self.opt_worker = OptimizeWorker(self.current_prompt, self.current_feedback)
        self.opt_worker.finished.connect(self.on_optimization_finished)
        self.opt_worker.error.connect(self.on_optimization_error)
        self.opt_worker.start()

    def on_optimization_finished(self, optimized_prompt):
        self.status_box.append("✅ Prompt Generator 优化完成。")
        self.output_box.setText(optimized_prompt)
        self.current_prompt = optimized_prompt
        # Save optimized prompt template persistently
        try:
            with open(OPTIMIZED_PROMPT_FILE, "w", encoding="utf-8") as f:
                json.dump(optimized_prompt, f, ensure_ascii=False, indent=2)
            self.status_box.append(f"💾 优化后的 Prompt Generator 模板已保存到 {OPTIMIZED_PROMPT_FILE}")
            self.optimized_prompt_template = optimized_prompt
        except Exception as e:
            self.status_box.append(f"⚠️ 保存优化后的 Prompt Generator 模板失败: {e}")
        self.optimize_btn.setEnabled(False)

    def on_optimization_error(self, msg):
        self.status_box.append(f"❌ 优化出错：{msg}")
        self.optimize_btn.setEnabled(True)

    def restore_default_template(self):
        confirm = QMessageBox.question(
            self,
            "确认恢复默认模板",
            "此操作将删除当前优化的 Prompt 模板并恢复为默认版本，是否继续？",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )

        if confirm != QMessageBox.Yes:
            self.status_box.append("⚠️ 已取消恢复默认模板操作。")
            return

        if os.path.exists(OPTIMIZED_PROMPT_FILE):
            try:
                os.remove(OPTIMIZED_PROMPT_FILE)
                self.status_box.append(f"🗑️ 已删除优化后的 Prompt Generator 模板文件（{OPTIMIZED_PROMPT_FILE}）。")
            except Exception as e:
                self.status_box.append(f"⚠️ 删除优化模板文件时出错: {e}")
        else:
            self.status_box.append("ℹ️ 未检测到优化模板文件，无需删除。")

        self.optimized_prompt_template = None
        self.status_box.append("✅ 已恢复为内置默认模板，后续将使用默认 Prompt Generator。")

    def show_current_prompt(self):
        # Display prompt in the following order:
        # 1. self.current_prompt if exists
        # 2. else self.optimized_prompt_template if exists
        # 3. else default build_sora_prompt with placeholders
        if self.current_prompt and self.current_prompt.strip():
            prompt_content = self.current_prompt
        elif self.optimized_prompt_template and str(self.optimized_prompt_template).strip():
            prompt_content = self.optimized_prompt_template
        else:
            # Use default prompt with placeholders
            prompt_content = build_sora_prompt(
                scene="示例场景",
                style="无特定风格要求",
                target="无具体预期效果",
                image_desc="无图片说明",
                shots_count="1"
            )
        msg = QMessageBox(self)
        msg.setWindowTitle("当前 Prompt")
        if len(prompt_content) > 500:
            msg.setText("Prompt 内容较长，请查看详细信息")
            msg.setDetailedText(prompt_content)
        else:
            msg.setText(prompt_content)
        # Make text selectable
        msg.setTextInteractionFlags(Qt.TextSelectableByMouse | Qt.TextSelectableByKeyboard)
        msg.exec()

    def generate_and_download_video(self):
        prompt = self.output_box.toPlainText().strip()
        if not prompt:
            self.status_box.append("⚠️ 请先生成 Sora Prompt 后再生成视频。")
            return
        save_path, _ = QFileDialog.getSaveFileName(self, "保存视频文件", "", "MP4 Files (*.mp4)")
        if not save_path:
            self.status_box.append("⚠️ 已取消视频保存。")
            return
        self.generate_video_btn.setEnabled(False)
        self.status_box.append("🎬 正在生成并下载视频（OpenAI API），请稍候...")
        self.video_worker = VideoGenerateWorker(prompt, save_path)
        self.video_worker.finished.connect(self.on_video_generated)
        self.video_worker.error.connect(self.on_video_generation_error)
        self.video_worker.start()

    def on_video_generated(self, path):
        self.status_box.append(f"✅ 视频生成并保存成功：{path}")
        self.generate_video_btn.setEnabled(True)

    def on_video_generation_error(self, msg):
        self.status_box.append(f"❌ 视频生成或下载失败：{msg}")
        self.generate_video_btn.setEnabled(True)

if __name__ == "__main__":
    app = QApplication([])
    window = SoraApp()
    window.show()
    app.exec()