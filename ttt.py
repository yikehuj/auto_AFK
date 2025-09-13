import os
import sys
import time
import re
from time import sleep
import keyboard
from PIL import Image, ImageFilter
import pytesseract
import subprocess
from datetime import datetime, timedelta

from Tools.scripts.verify_ensurepip_wheels import verify_wheel
from tqdm import tqdm

'''
        此版本基本实现了直播的自动刷新，该版本在vivo pad 2实现，获取屏幕截图，分块截取获得相应的信息，再根据信息执行相关的操作。
        目前版本功能：
            1、判断直播是否存在，若直播已结束则滑动进入其他直播，若正在直播，则进行进一步的操作。
            2、检测福袋存在与否，通过截取屏幕的指定位置通过判断指定的像素点的红绿蓝色彩值来判定是否有福袋的存在，并记录下当前坐标值
        再通过pytesseract库实现文字的识别，将福袋剩余时间记录下来。
            3、通过给定的坐标值来点击屏幕对应的位置。
            4、判断超过false_time次的直播间定义为无福袋获取的，超过指定值后切换其他直播间。
            5、对抽奖结果的处理，因为还没有抽到过，没有对应的过程参照，该功能只有判断选定区域有无‘没有’字段再点击‘我知道了’的功能。
        未来获取相应的结果后会有更新。
        目前版本问题：
            1、时间的获取可能因为识别有差错而等待错误的时间。
            2、只能判定简单的发送评论来参与抽奖。
            3、偶尔出现的点击错误。
            4、·······
        未来更新：
            1、实现对单一直播间的持续停留。
            2、更新结果处理（针对抽奖成功的界面（希望可以抽到吧））。
            3、针对抽奖算法，选择直播人数合适，剩余时间合适（或更多参数）的直播间抽奖。
            4、判断抽奖物品的名称。
            5、针对可能会存在的验证界面进行处理。
            
                                                                                    Version 1.0.0
                                                                                            WRITEN BY Yikehuj
                                                                                                202410201606
                                                                                                
                                                                                                
        此次更新关于检测时间出问题而导致程序报错退出的解决方案，新增加对得到奖励的截图保存（真抽到就好了）
                                                                                    Version 1.0.1
                                                                                            WRITEN BY Yikehuj
                                                                                                202410212229
                                                                                                
                                                                                                
        此次更新列表：
            def click_join(self, area, name)：新增判断参与条件，满足条件的即可继续进行下去。
            def verify_time(self)：此函数确保self.time的正确生成，并返回1/0代表是否进行后续操作
            def comprehensive_live_2(self):优化了整体的代码设计，减去部分的多余代码，新增多个判断以确保满足抽奖条件
                                                                                    Version 1.0.2
                                                                                            WRITEN BY Yikehuj
                                                                                                202410222323
'''


def wait_time(duration):
    print(f"Sleeping for {duration} seconds...")
    for _ in tqdm(range(duration), desc="Progress", ncols=100):
        time.sleep(1)


class lottery_live:
    def __init__(self):
        self.device_id = 'my pad'
        self.x = 2800
        self.y = 1968
        self.screen = 'D:/'
        self.screen_path = 'D:/'
        self.lang = 'chi_sim'
        self.area_x = 0
        self.area_y = 0
        self.time = 0
        self.out_of_time = 600
        self.click_place = (self.area_x, self.area_y)
        self.area_dictionary = {'参与任务': ((40, 1500), (2760, 1700)),
                                '福袋按钮': ((50, 270), (610, 360)),
                                '参与按钮': ((1030, 1750), (1750, 1850)),
                                '空白位置': (2200, 800),
                                '屏幕滑动': ((1100, 800), (1100, 300)),
                                '直播结束': ((1000, 153), (1800, 370)),
                                '时间区域': ((60, 330), (130, 370)),
                                '结果显示': ((2100, 550), (2450, 1100)),
                                '知道按钮': (2280, 1070),
                                '屏幕返回': ((0, 700), (350, 700))}
        self.mission = 'mission.png'
        self.lucky_bag = 'lucky_bag.png'
        self.join_place = 'join.png'
        self.live_status = 'live.png'
        self.time_get = 'time_get.png'
        self.result = 'result.png'
        self.success = 'success.png'

    # 获取连接的设备列表
    def get_device(self):
        result = subprocess.run(['adb', 'devices'], capture_output=True, text=True)
        devices = re.findall(r'(.*?)\tdevice', result.stdout[24:])
        if devices:
            self.device_id = devices[0]  # 假设只连接了一个设备
            print(f"检测到设备: {self.device_id}")
        else:
            print("无设备连接.")
            return False

    # 获取全部屏幕截图
    def get_screen(self):
        screenshot_path = '/sdcard/screen.png'
        local_dir = 'D:/yikehuj/file_/douyin_guaji/screenshot'
        self.screen = local_dir
        local_path = os.path.join(local_dir, 'screen.png')

        # 确保本地目录存在
        os.makedirs(local_dir, exist_ok=True)
        # 使用 adb 命令截取屏幕
        subprocess.run(['adb', '-s', self.device_id, 'shell', 'screencap', '-p', screenshot_path])
        # 将截图从设备传输到本地
        subprocess.run(['adb', '-s', self.device_id, 'pull', screenshot_path, local_path], stdout=subprocess.DEVNULL)
        # 删除照片
        # os.remove(local_path)
        self.screen_path = 'D:/yikehuj/file_/douyin_guaji/screenshot/screen.png'

    # 从全部截图中截取屏幕且可查看屏幕中的文字
    def part_screen(self, area, identification, name):
        output_path = self.screen + '/' + name
        img = Image.open(self.screen_path)
        cropped_img = img.crop((area[0][0], area[0][1], area[1][0], area[1][1]))
        cropped_img.save(output_path)

        # 识别文字
        if identification == 1:
            gray_img = cropped_img.convert('L')

            # 进行二值化处理，假设白色文字的像素值接近255
            binary_img = gray_img.point(lambda x: 255 if x > 200 else 0)
            text = pytesseract.image_to_string(binary_img, lang=self.lang)
            reformatted_text = text.replace(' ', '').replace('\n', '')
            return reformatted_text
        else:
            return cropped_img

    # 将屏幕截图截取福袋出现区域并判断是否存在福袋，返回位置信息
    def determination_lucky_bag(self, area, name):
        area_image = self.part_screen(area, 0, name)
        pic_new = area_image.convert('RGBA')
        pix = pic_new.load()
        for x in range(0, 560):
            if (197 <= pix[x, 44][0] <= 203 and
                    167 <= pix[x, 44][1] <= 178 and
                    239 <= pix[x, 44][2] <= 245):
                self.area_x = x + area[0][0]
                self.area_y = 44 + area[0][1]
                self.click_place = (self.area_x, self.area_y)
                return 1
            if x + 1 >= 560:
                return 0

    # 点击给定位置
    def click_screen(self, place):
        try:
            subprocess.run(['adb', '-s', self.device_id, 'shell', 'input', 'tap', str(place[0]), str(place[1])])
        except Exception as e:
            print(f"点击屏幕位置 ({place[0]}, {place[1]}) 时出错: {e}")

    # 点击参与
    def click_join(self, area, name):  # 需要检测按钮的内容，如果内容是一键发评论则可以参与，如果为参与粉丝团则可以，且会有其他操作
        self.get_screen()
        area_image = self.part_screen(area, 0, name)  # 得到区域图片
        area_text = self.part_screen(area, 1, name)  # 得到区域文字
        # 将屏幕截图截取福袋出现区域
        pic_new = area_image.convert('RGBA')
        pix = pic_new.load()
        x = 0
        mark = 0
        for x in range(0, 720):
            if pix[x, 50][0] == 255 and pix[x, 50][1] == 255 and pix[x, 50][2] == 255:
                # 找到按钮位置
                self.area_x = x + area[0][0]
                self.area_y = 50 + area[0][1]
                self.click_place = (self.area_x, self.area_y)
                # 判断按钮区域的文字信息,存在指定的消息文字执行对应操作
                if '发表评论' in area_text:
                    print('参与条件：发评论')
                    mark = 1
                    self.click_screen(self.click_place)
                    break
                else:
                    # 遇到其他要求提示无法参加，点击空白回到直播界面
                    print('多条件无法参加')
                    self.click_screen(self.area_dictionary['空白位置'])
                    break
        if x == 719:
            print('不可以再参加')
            self.click_screen(self.area_dictionary['空白位置'])
        return mark

    # 滑动屏幕
    def swipe_screen(self, duration=300):
        swipe_place = self.area_dictionary['屏幕滑动']
        try:
            subprocess.run(['adb', '-s', self.device_id, 'shell', 'input', 'swipe',
                            str(swipe_place[0][0]), str(swipe_place[0][1]),
                            str(swipe_place[1][0]), str(swipe_place[1][1]),
                            str(duration)])
            sleep(0.7)
        except Exception as e:
            print(f"滑动屏幕时出错: {e}")

    # 返回
    def swipe_screen_back(self, duration=300):
        swipe_place = self.area_dictionary['屏幕返回']
        try:
            subprocess.run(['adb', '-s', self.device_id, 'shell', 'input', 'swipe',
                            str(swipe_place[0][0]), str(swipe_place[0][1]),
                            str(swipe_place[1][0]), str(swipe_place[1][1]),
                            str(duration)])
        except Exception as e:
            print(f"滑动屏幕时出错: {e}")

    #  判断直播是否存在(此步骤会进行一次全部截图)
    def judge_live(self):
        self.get_screen()
        text = self.part_screen(self.area_dictionary['直播结束'], 1, self.live_status)
        if '直播已结束' in text:
            self.swipe_screen()
            return 1
        else:
            return 0

    # 识别剩余时间
    def last_time(self):
        self.area_dictionary['时间区域'] = ((60 + self.area_x - 60, 330), (130 + self.area_x - 60, 370))
        get_time = pytesseract.image_to_string(
            self.part_screen(self.area_dictionary['时间区域'], 0, self.time_get),
            lang='eng', config='--psm 10 --oem 3 -c '
                               'tessedit_char_whitelist=0123456789').strip()
        if get_time:
            try:
                self.time = int(get_time[:2]) * 60 + int(get_time[2:])
            except ValueError:
                print("识别出的时间格式不正确，无法转换为整数", get_time)
                self.time = 0
                return  0
        else:
            print("未能识别出任何时间", get_time)
            self.time = 0
            return 0

    # 判断时间，如果没识别出时间，返回0，重新识别，知道识别出时间。
    # 识别出的时间如果超过指定时间，切换直播间。不超过则进行后续操作
    def verify_time(self):
        self.last_time()
        while True:
            if self.time == 0:
                self.last_time()
            else:
                if self.time > self.out_of_time:
                    print('超过%d秒，切换直播间' % self.out_of_time)
                    verify_mark = 0
                    self.swipe_screen(300)
                    break
                else:
                    # time != 0 and time <= out of time
                    verify_mark = 1
                    break
        return verify_mark

    # 检查抽奖结果
    def check_result(self):
        self.get_screen()
        text_result = self.part_screen(self.area_dictionary['结果显示'], 1, self.result)
        if "没有" in text_result:
            print('没有抽中')
            self.click_screen(self.area_dictionary['知道按钮'])
            self.click_screen(self.area_dictionary['空白位置'])
        if "恭喜" in text_result:
            print('恭喜获得奖励！')
            self.part_screen(self.area_dictionary['结果显示'], 0, self.success)
            self.click_screen(self.area_dictionary['空白位置'])

    # 一个完整的抽奖循环
    def comprehensive_live_1(self):
        self.get_device()
        raffle_time = 1
        false_time = -1
        while True:
            if keyboard.is_pressed('q'):
                print("检测到 'q' 键，退出循环")
                break
            status = self.judge_live()  # 判断是否在直播，结束为1，并下滑到下一个直播间，在直播为0
            if status == 1:
                print('直播已经结束，为你滑动到下一个')  # return 1 显示下滑
            else:
                print('直播未结束')  # 在直播则进行下面操作
                for find_times in range(0, 4):  # 循环检测是否有福袋存在
                    self.get_screen()  # 截取全屏
                    status = self.determination_lucky_bag(self.area_dictionary['福袋按钮'], self.lucky_bag)  # 检测福袋
                    if status == 1:  # 存在福袋进行以下操作
                        print('找到福袋')
                        self.last_time()  # 检测判断剩余时间
                        while True:
                            if self.time == 0:
                                self.last_time()
                                break
                            else:
                                if self.time > 900:
                                    self.time = 10
                                break
                        self.click_screen(self.click_place)  # 点击从determination_lucky_bag返回的位置
                        sleep(3)  # 等待设备反应，得到新界面
                        self.click_join(self.area_dictionary['参与按钮'], self.join_place)  # 重新截取全屏，定位参与按钮位置
                        print('\n已参与%d次' % raffle_time)
                        raffle_time = raffle_time + 1
                        wait_time(self.time - 5)  # 等待福袋倒计时
                        self.check_result()  # 检测结果
                        break
                    else:
                        false_time = (false_time + 1) % 3
                        print('%d次未找到福袋' % (false_time + 1))
                        if false_time == 2:
                            print('没有福袋，更换直播间')
                            self.swipe_screen(300)
                            break
                        sleep(2)

    def comprehensive_live_2(self):
        self.get_device()
        raffle_time = 1
        false_time = -1
        while True:
            status = self.judge_live()  # 判断是否在直播，结束为1，并下滑到下一个直播间，在直播为0
            if status == 1:
                print('直播已经结束，为你滑动到下一个')  # return 1 显示下滑
            else:
                print('直播未结束')  # 在直播则进行下面操作
                # 检测福袋
                while True:
                    self.get_screen()
                    exist_val = self.determination_lucky_bag(self.area_dictionary['福袋按钮'], self.lucky_bag)
                    # 得到福袋位置信息self.click_place
                    if exist_val == 1:
                        print('检测到福袋')
                        false_time = -1
                        mark = self.verify_time()
                        if mark == 1:  # 得到小于指定值的时间self.time
                            # 时间满足条件执行下面操作
                            self.click_screen(self.click_place)  # 点击福袋
                            sleep(3)
                            join_mark = self.click_join(self.area_dictionary['参与按钮'], self.join_place)
                            # 重新截取全屏，定位参与按钮位置
                            if join_mark == 1:
                                print('累计参与%d次' % raffle_time)
                                raffle_time = raffle_time + 1
                                wait_time(self.time)  # 等待福袋倒计时
                                self.check_result()  # 检测结果
                                break
                            else:
                                self.swipe_screen()
                                break
                        else:
                            # 不满足时间条件，self.verify_time()会切换直播间
                            break
                    else:
                        false_time = (false_time + 1) % 3
                        print('%d次未找到福袋' % (false_time + 1))
                        if false_time == 2:
                            print('没有福袋，更换直播间')
                            false_time = -1
                            self.swipe_screen(300)
                            break
                        sleep(2)


if __name__ == '__main__':
    live_gift = lottery_live()
    live_gift.comprehensive_live_2()
# l = lottery_live()
# l.get_device()
# l.swipe_screen_back()
