' 后台静默启动考研工作台 AI 代理服务（不弹窗、不依赖对话进程）
' 用法：双击本文件，或由 start_proxy.vbs 调用
Set sh = CreateObject("WScript.Shell")
sh.CurrentDirectory = "G:\会计考研工作台交付包\考研工作台"
sh.Run """C:\Users\kass\.workbuddy\binaries\python\versions\3.13.12\pythonw.exe"" ""AI代理.py""", 0, False
