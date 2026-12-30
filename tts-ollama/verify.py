
import struct
data = open("tts-ollama/hola_mundo.wav","rb").read()
print("size:", len(data))
print("magic:", data[:4], "fmt:", data[8:12])
print("RIFF size field:", struct.unpack_from("<I",data,4)[0], "(should be ~", len(data)-8, ")")
off=12
chunks=[]
while off+8<=len(data):
    name=data[off:off+4].decode("latin1","replace")
    sz=struct.unpack_from("<I",data,off+4)[0]
    chunks.append((name,sz))
    off=off+8+sz
    if off%2: off+=1
    if name=="data": break
print("chunks:", chunks)
print("data chunk size =", chunks[-1][1] if chunks else None, "(should be", len(data)-44, ")")
print("VALID WAV:", data[:4]==b"RIFF" and data[8:12]==b"WAVE" and chunks and chunks[-1][0]=="data")
