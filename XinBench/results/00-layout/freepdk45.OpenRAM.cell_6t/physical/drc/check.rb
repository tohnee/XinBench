macro = RBA::Macro.new("/workspace/XinBench/layout/resource/drc.lydrc")
macro.text += "\nFile.write(\"complete.txt\", \"complete\\n\")\n"
raise "macro error" unless macro.run == 0
