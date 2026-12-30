macro = RBA::Macro.new("/workspace/XinBench/layout/resource/lvs.lylvs")
macro.text += "\nrequire \"json\"\nFile.write(\"layer-map.json\", JSON.generate({\"metal1\" => lvs_data.layer_name(lvs_data.layer_of(metal1.data))}))\n\nFile.write(\"complete.txt\", \"complete\\n\")\n"
raise "macro error" unless macro.run == 0
