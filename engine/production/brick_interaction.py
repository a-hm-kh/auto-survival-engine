"""C.1: interaction anchors for the actual furniture in the six world sets.

Pose selection never rescales the actor. Only the first actor uses the
requested interaction. Other actors keep their normal slots.
"""
from dataclasses import dataclass
import math
import re

KINDS=("auto","none","sit","work","read","phone")

def selection(scene):
    mode=scene.get("brick_interaction","none")
    if mode not in KINDS:raise ValueError("unsupported brick_interaction")
    if mode!="auto":return mode
    text=" ".join(str(scene.get(k,"")) for k in ("action","motion")).lower()
    text=re.sub(r"[\u064b-\u065f\u0670]","",text).translate(str.maketrans("أإآى","اااي"))
    if re.search(r"\b(?:typing|types|type on|works at (?:the|a) desk|uses (?:the|a) computer)\b|يكتب على الحاسوب|يعمل على (?:الحاسوب|الكمبيوتر)|يعمل علي (?:الحاسوب|الكمبيوتر)",text):return "work"
    if re.search(r"\b(?:reads|reading|read a book)\b|يقرا|تقرأ|تقرا|قراءة كتاب",text):return "read"
    if re.search(r"\b(?:checks (?:the|a|his|her) phone|uses (?:the|a|his|her) phone|looks at (?:the|a|his|her) phone)\b|ينظر الي الهاتف|تستخدم الهاتف|يستخدم الهاتف",text):return "phone"
    if re.search(r"\b(?:sits|sitting|sit down|seated)\b|يجلس|تجلس|جالس|جلوس",text):return "sit"
    return "none"

@dataclass(frozen=True)
class Interaction:
    name:str="none"
    slot:tuple=()
    seat:float=0.
    gesture:str="rest"
    prop:str="none"

# x, ground y, z of actual seat center, top surface y, forward offset
SEATS={
    "street":(270.,.7,440.,57.,10.),
    "house":(275.,.7,420.,57.,10.),
    "park":(-220.,-2.,30.,57.,10.),
    "office":(-155.,.6,-158.,53.,12.),
    "classroom":(-206.,.6,-153.,53.,12.),
    "living_room":(-135.,.6,-152.,56.,22.),
}

def resolve(scene,kind,count):
    mode=selection(scene)
    if scene.get("brick_environment")!="rich" or not count:return Interaction()
    if mode=="work" and kind not in ("office","classroom"):return Interaction()
    if mode=="none":return Interaction()
    if mode=="phone":return Interaction(mode,gesture="phone",prop="phone")
    # Reading at a desk remains standing in C.1: a held vertical book
    # would otherwise cut through the existing desk surface.
    if mode=="read" and kind in ("office","classroom"):
        return Interaction(mode,gesture="read",prop="book")
    if kind not in SEATS:return Interaction()
    x,y,z,top,offset=SEATS[kind]
    return Interaction(mode,(x,y,z+offset),top-y,
                       "desk_work" if mode=="work" else "read" if mode=="read" else "rest",
                       "book" if mode=="read" else "none")

def actor_setup(scene,kind,slots,gesture,prop):
    interaction=resolve(scene,kind,len(slots))
    slots=list(slots)
    if interaction.slot:slots[0]=interaction.slot
    if interaction.name!="none":
        # A seated speaker can still talk, point or wave without standing.
        gesture=gesture if interaction.name=="sit" and gesture in ("talk","point","wave") else interaction.gesture
        prop=interaction.prop
    return slots,interaction,gesture,prop
