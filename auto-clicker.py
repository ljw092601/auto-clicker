import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox
import json
from pynput.mouse import Controller, Button
from pynput import keyboard
from PIL import ImageGrab

class AutoClicker:
    def __init__(self):
        self.running = False
        self.program_running = True
        self.mouse = Controller()
        
        self.actions = [] 
        self.stop_condition = None

        self.thread = threading.Thread(target=self.click_loop)
        self.thread.start()

    def start_clicking(self):
        self.running = True

    def stop_clicking(self):
        self.running = False

    def record_action(self, delay):
        pos = self.mouse.position
        action = {'pos': pos, 'delay': delay}
        self.actions.append(action)
        return action

    def update_action_delay(self, index, new_delay):
        if 0 <= index < len(self.actions):
            self.actions[index]['delay'] = new_delay
            return self.actions[index]
        return None

    def set_stop_condition(self):
        x, y = self.mouse.position
        screen = ImageGrab.grab(bbox=(x, y, x+1, y+1)) 
        rgb = screen.getpixel((0, 0))
        self.stop_condition = {'pos': (x, y), 'color': rgb}
        return (x, y), rgb

    def clear_records(self):
        self.actions = []
        self.stop_condition = None

    # --- 파일 저장/불러오기 로직 ---
    def save_to_file(self, filename):
        data = {
            'actions': self.actions,
            'stop_condition': self.stop_condition
        }
        with open(filename, 'w') as f:
            json.dump(data, f, indent=4)

    def load_from_file(self, filename):
        with open(filename, 'r') as f:
            data = json.load(f)
            
        self.actions = data.get('actions', [])
        
        # JSON은 튜플을 리스트로 저장하므로, 다시 튜플로 변환해주는 작업이 필요
        for action in self.actions:
            action['pos'] = tuple(action['pos'])
            
        self.stop_condition = data.get('stop_condition')
        if self.stop_condition:
            self.stop_condition['pos'] = tuple(self.stop_condition['pos'])
            self.stop_condition['color'] = tuple(self.stop_condition['color'])

    def exit(self):
        self.stop_clicking()
        self.program_running = False
        self.thread.join()

    def check_stop_condition(self):
        if self.stop_condition is None:
            return False

        target_x, target_y = self.stop_condition['pos']
        target_r, target_g, target_b = self.stop_condition['color']

        screen = ImageGrab.grab(bbox=(target_x, target_y, target_x+1, target_y+1))
        current_r, current_g, current_b = screen.getpixel((0, 0))

        margin = 15
        if (abs(target_r - current_r) < margin and
            abs(target_g - current_g) < margin and
            abs(target_b - current_b) < margin):
            return True
        return False

    def click_loop(self):
        while self.program_running:
            if self.running:
                if self.actions:
                    for action in self.actions:
                        if not self.running: break
                        
                        self.mouse.position = action['pos']
                        time.sleep(0.05)
                        self.mouse.click(Button.left)
                        time.sleep(action['delay'])

                    if self.running and self.check_stop_condition():
                        self.stop_clicking()
                        # UI 업데이트는 메인 스레드에서 처리하는게 원칙이나 편의상 여기서 호출
                        # 실제 배포용이라면 queue나 event 사용 권장
                        status_label.config(text="■ 루프 완료 후 조건 감지됨! 중지.", fg="red")
                
                else:
                    self.mouse.click(Button.left)
                    time.sleep(1.0)
            else:
                time.sleep(0.1)

# --- GUI 로직 ---

clicker = AutoClicker()

def update_color_preview(rgb):
    if rgb:
        color_hex = '#%02x%02x%02x' % rgb 
        color_canvas.config(bg=color_hex)
    else:
        color_canvas.config(bg="SystemButtonFace")

def refresh_ui_from_data():
    """데이터 로드 후 화면 갱신"""
    # 1. 리스트박스 갱신
    listbox.delete(0, tk.END)
    for i, action in enumerate(clicker.actions):
        log_text = f"[{i}] 좌표:{action['pos']} | 대기:{action['delay']}초"
        listbox.insert(tk.END, log_text)
    
    # 2. 색상 조건 갱신
    if clicker.stop_condition:
        pos = clicker.stop_condition['pos']
        rgb = clicker.stop_condition['color']
        lbl_condition.config(text=f"위치:{pos}\nRGB:{rgb}", fg="black")
        update_color_preview(rgb)
    else:
        lbl_condition.config(text="설정 안됨", fg="gray")
        update_color_preview(None)

def save_file():
    if not clicker.actions and not clicker.stop_condition:
        messagebox.showwarning("경고", "저장할 데이터가 없습니다.")
        return

    filename = filedialog.asksaveasfilename(
        defaultextension=".json",
        filetypes=[("JSON Files", "*.json"), ("All Files", "*.*")]
    )
    if filename:
        try:
            clicker.save_to_file(filename)
            status_label.config(text=f"저장 완료: {filename.split('/')[-1]}", fg="blue")
        except Exception as e:
            messagebox.showerror("에러", f"저장 중 오류 발생: {e}")

def load_file():
    filename = filedialog.askopenfilename(
        filetypes=[("JSON Files", "*.json"), ("All Files", "*.*")]
    )
    if filename:
        try:
            clicker.stop_clicking() # 불러올 때는 일단 정지
            clicker.load_from_file(filename)
            refresh_ui_from_data()
            status_label.config(text=f"불러오기 완료: {filename.split('/')[-1]}", fg="blue")
        except Exception as e:
            messagebox.showerror("에러", f"불러오기 실패: {e}")

def on_key_press(key):
    if key == keyboard.Key.f6:
        pos, rgb = clicker.set_stop_condition()
        lbl_condition.config(text=f"위치:{pos}\nRGB:{rgb}", fg="black")
        update_color_preview(rgb)

    elif key == keyboard.Key.f7:
        if not clicker.running:
            try:
                delay = float(entry_speed.get())
            except ValueError:
                delay = 0.5
            
            action = clicker.record_action(delay)
            log_text = f"[{len(clicker.actions)-1}] 좌표:{action['pos']} | 대기:{delay}초"
            listbox.insert(tk.END, log_text)
            listbox.yview(tk.END)

    elif key == keyboard.Key.f8:
        if clicker.running:
            clicker.stop_clicking()
            status_label.config(text="상태: 사용자가 중지함", fg="orange")
        else:
            clicker.start_clicking()
            status_label.config(text="상태: 실행 중...", fg="green")

def modify_selected_item():
    try:
        selected_indices = listbox.curselection()
        if not selected_indices: return
        index = selected_indices[0]
        new_delay = float(entry_speed.get())
        updated_action = clicker.update_action_delay(index, new_delay)
        if updated_action:
            new_text = f"[{index}] 좌표:{updated_action['pos']} | 대기:{new_delay}초"
            listbox.delete(index)
            listbox.insert(index, new_text)
            listbox.selection_set(index)
            status_label.config(text=f"{index}번 항목 수정 완료!", fg="blue")
    except ValueError:
        pass

def clear_list():
    clicker.clear_records()
    refresh_ui_from_data()
    status_label.config(text="상태: 초기화됨", fg="blue")

# --- UI 구성 ---
root = tk.Tk()
root.title("Ultimate Auto Clicker")
root.geometry("400x650")

# 상단 메뉴 (파일 저장/로드)
frame_file = tk.Frame(root, pady=5, bg="#eeeeee")
frame_file.pack(fill=tk.X)
tk.Button(frame_file, text="📂 불러오기", command=load_file, width=12).pack(side=tk.LEFT, padx=10)
tk.Button(frame_file, text="💾 저장하기", command=save_file, width=12).pack(side=tk.RIGHT, padx=10)

# 설명
tk.Label(root, text="[F6]: 멈춤 색상  [F7]: 좌표 기록  [F8]: 시작/중지", 
         font=("Arial", 10, "bold"), pady=8).pack(fill=tk.X)

status_label = tk.Label(root, text="상태: 대기 중", fg="blue", font=("Arial", 11))
status_label.pack(pady=5)

# 1. 색상 감지
frame_color = tk.LabelFrame(root, text="중지 조건 (루프 종료 후 검사)", padx=10, pady=5)
frame_color.pack(pady=5, padx=15, fill=tk.X)
lbl_condition = tk.Label(frame_color, text="설정 안됨", font=("Arial", 9))
lbl_condition.pack(side=tk.LEFT)
color_canvas = tk.Canvas(frame_color, width=30, height=30, bg="SystemButtonFace", relief="solid", borderwidth=1)
color_canvas.pack(side=tk.RIGHT)

# 2. 시간 설정
frame_input = tk.LabelFrame(root, text="시간 설정 및 수정", padx=10, pady=10)
frame_input.pack(pady=5, padx=15, fill=tk.X)
tk.Label(frame_input, text="대기 시간(초):").pack(side=tk.LEFT)
entry_speed = tk.Entry(frame_input, width=8, font=("Arial", 11), justify='center')
entry_speed.insert(0, "1.0")
entry_speed.pack(side=tk.LEFT, padx=5)
tk.Button(frame_input, text="선택 항목 수정", command=modify_selected_item, bg="#e1f5fe").pack(side=tk.LEFT, padx=5)

# 3. 리스트박스
frame_list = tk.Frame(root)
frame_list.pack(pady=5, padx=15, fill=tk.BOTH, expand=True)
scrollbar = tk.Scrollbar(frame_list)
scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
listbox = tk.Listbox(frame_list, height=10, yscrollcommand=scrollbar.set, font=("Consolas", 10))
listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
scrollbar.config(command=listbox.yview)

# 4. 초기화
tk.Button(root, text="전체 초기화", command=clear_list, bg="#ffdddd").pack(pady=10, fill=tk.X, padx=15)

listener = keyboard.Listener(on_press=on_key_press)
listener.start()

root.mainloop()

clicker.exit()
listener.stop()