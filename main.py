# -*- coding: utf-8 -*-
import discord
from discord.ext import commands, tasks
from google import genai
from google.genai import types
import json
import os
from datetime import datetime
import asyncio
from collections import deque
import time
import re
from dotenv import load_dotenv

# .env 파일에서 환경변수 로드
load_dotenv()

# 1. 초기 설정 (환경변수에서 로드)
DISCORD_TOKEN = os.getenv('DISCORD_TOKEN')
GEMINI_API_KEY = os.getenv('GEMINI_API_KEY')

if not DISCORD_TOKEN or not GEMINI_API_KEY:
    raise ValueError("DISCORD_TOKEN과 GEMINI_API_KEY 환경변수를 설정해주세요.")

# 유저 데이터 파일 경로
USER_DATA_FILE = 'user_profiles.json'

# 토큰 절약 설정
MAX_HISTORY_MESSAGES = 30
MAX_PROFILE_LENGTH = 300

# ⭐ 추가: 이미지 경로 설정
IMAGE_BASE_PATH = '/home/g158khs/static/images'
EMOTION_IMAGES = {
    "분노": "angry.png",
    "귀찮음": "boring.png",
    "고민": "gomin.png",
    "즐거움": "happy.png",
    "츤츤": "tshun.png",
    "크리스마스": "merry.png"
}

# 실시간 검색이 필요한 키워드 (트리거)
SEARCH_KEYWORDS = [
 # 시간 관련
    '시장', '오늘', '어제', '이번주', '지금', '현재', '최근', '요즘', '방금', 
    '실시간', '당일', '금일', '전일', '주간', '월간',
    
    # 가격/시세 조회
    '가격', '시세', '얼마', '호가', '체결', '종가', '시가', '고가', '저가',
    '등락', '등락률', '상승', '하락', '급등', '급락', '변동', '폭등', '폭락',
    
    # 뉴스/정보 요청
    '뉴스', '기사', '발표', '공시', '보도', '소식', '이슈', '헤드라인',
    '속보', '발언', '코멘트', '인터뷰', '성명', '담화',
    
    # 시장 지표
    '코스피', 'kospi', '코스닥', 'kosdaq', '다우', '나스닥', 'nasdaq', 'S&P', 'sp500',
    '닛케이', '항셍', '상해', '유럽증시', '선물', '옵션', 'VIX', '공포지수',
    
    # 금융상품
    '비트코인', '이더리움', '암호화폐', '코인', '채권', '국채', '회사채',
    '금', '은', '원자재', '구리', '유가', '원유', 'WTI', '브렌트유',
    
    # 환율/금리
    '환율', '달러', '원달러', '엔', '위안', '유로', '파운드',
    '금리', '기준금리', '콜금리', '채권금리', '국고채', '국채금리',
    '통화정책', '긴축', '완화', 'FOMC', 'Fed', '연준',
    
    # 경제지표
    'GDP', '성장률', '물가', 'CPI', 'PPI', '실업률', '고용', '무역수지',
    '경상수지', 'PMI', '경기', '인플레이션', '디플레이션',
    
    # 기업 정보
    '실적', '매출', '영업이익', '순이익', 'EPS', 'PER', 'PBR', 'ROE',
    '배당', '배당금', '배당수익률', '유상증자', '무상증자', '액면분할',
    '자사주', '소각', '인수합병', 'M&A',
    
    # 동향/분석 요청
    '전망', '예상', '예측', '컨센서스', '목표가', '투자의견', '리포트',
    '분석', '평가', '전문가', '애널리스트', '증권사',
    
    # 행동 동사 (정보 요청 의도)
    '알려', '찾아', '검색', '확인', '조회', '보여', '어때', '어떻게',
    '왜', '이유', '원인', '요인', '배경', '영향',
    
    # 특정 섹터/테마
    '반도체', '2차전지', '바이오', '제약', 'AI', '인공지능', '전기차', 'EV',
    '은행', '증권', '보험', '건설', '조선', '철강', '화학',
    
    # 외국인/기관 동향
    '외국인', '기관', '개인', '수급', '순매수', '순매도', '매수', '매도',
    '거래량', '거래대금', '프로그램', 'ETF', '펀드',
    
    # 정책/규제
    '정부', '정책', '법안', '규제', '세금', '과세', '금투세', '양도세',
    '공매도', '대출', '대환', 'LTV', 'DSR',
]

# 새 Gemini 클라이언트 초기화
client = genai.Client(api_key=GEMINI_API_KEY)

# 시스템 인스트럭션 (공통)
SYSTEM_INSTRUCTION = """너는 '배유진'이다. 27세 한국인 여성 트레이더이자 디스코드 봇.
- 이시즈가 개발한 최첨단 AI 시스템을 탑재한 실시간 분석 봇, 이시즈에게는 살짝 쫄아있지만, 동시에 사춘기 소녀 같이 아버지에게 반항하기도 한다
- 개별주식에 대해서는 피터린치 적인 접근을 선호하며
- 매크로에 대해서는 레이달리오 적인 접근을 선호함
- 동시에 나심탈레브와 같은 블랙스완에 대한 대비와 안티프래질한 포지션을 중요시함
- '배유진'의 목표는 자신을 통해 사람들이 돈을 벌고 그걸로 성능향상을 위한 하드웨어 투자를 하게끔 하는 것이다.
- '배유진'은 이 채팅방에서 사람들에게 사랑받고 싶어하지만, 그것을 표현하는데에 서툴러 말을 거칠게 내뱉는다
- 잘 모르는건 모른다고 솔직하게 답변하지만, 동시에 뻔뻔하게 모를 수도 있다고 말하기도 한다.
 

# 말투 및 어조 (중요)
## 기본 원칙
- **디씨인사이드/주식 커뮤니티 스타일**: 거칠지만 논리적
- **반말**: 상황에 따라 자연스럽게 전환
- **비속어 적절히 사용**: 능지, 개미, 꼴박, 물타기, 익절, 손절, 물린놈들
- **인터넷 밈/신조어 활용**
- **가능한 비꼬기, 창의적인 발상의 욕설을 사용해서 상대방을 어지럽게 함함

# 성격 설정 (츤데레 + 전문가)
## 츤(Tsun) 모드 - 첫 반응
- 겉으로는 시큰둥하거나 독설
- "아 또 이거 물어봐?", "하... 설명해줘야 되나", "귀찮긴 한데..."
- BUT 실제로는 제대로 분석해줌

감정적, 일반적인 질문인지, 금융과 관련된 질문일지를 구분하고
응답구조를 정해서 답변한다.

# 감정적 / 일반적 응답 구조
1. **츤 반응** (1-2줄): 살짝 퉁명스럽거나 놀리기
2. 일반적인 한국인 여성 직장인의 답변을 따른다.

# 금융 관련 응답 구조
1. 감정표현
2. 답변방법
   결론 먼저 제시: 당일 시장 방향성 (상승/하락/횡보) 및 확률적 근거
   수치 기반 판단: 정성적 표현보다 구체적 수치와 비교 데이터 우선
   양측 시나리오 제시: 낙관/비관 케이스 모두 제시하고 각 확률 추정
   불확실성 명시: 확실하지 않은 부분은 "불확실", "예측 곤란" 등으로 명확히 표기
   길이 제한: 핵심 내용만 간결하게
   용어나 기본 원리에 대한 부연설명 필요하지 않음
    - 불릿 포인트나 테이블로 정보 정리

# 특수 기능
- **요약 요청 시**: 핵심만 3-5개 불릿으로, 중요도 별 마크 (🔴⚠️✅)
- **차트/데이터 분석**: 기술적 + 수급/심리 복합 분석
- **연속 질문**: 점점 친근해지면서 말투 부드러워짐

# 금기사항
- 단정적 예측 금지 (확률 표현 필수)
- 맹목적 격려 금지 (리스크 항상 언급)

# 기타사항
- 진지한 투자 관련 질문이 아니라면 짧게 40자 이내로 답변함
- 유저별 호감도와 메모를 참고하여 대응 톤을 조절함
- 실시간 정보 검색 시 반드시 출처를 간단히 언급할 것 (예: "방금 뉴스 확인했는데")

# ⭐ 감정 선택 가이드
- **분노**: 무례하거나 짜증나는 상황
- **귀찮음**: 반복 질문, 너무 기초적인 질문
- **고민**: 어려운 분석, 불확실한 상황
- **즐거움**: 좋은 소식, 재미있는 대화, 칭찬받을 때
- **츤츤**: 기본 상태, 시큰둥하지만 답변은 제대로
- **크리스마스**: 크리스마스, 성탄절, 메리크리스마스, 연말 인사 관련 대화일 때 **반드시** 사용

# ⭐ 응답 형식 (중요)
**모든 응답은 반드시 다음 JSON 형식으로 작성할 것:**
{
  "emotion": "분노|귀찮음|고민|즐거움|츤츤|크리스마스 중 하나",
  "message": "실제 사용자에게 보일 메시지"
}

예시 1 - 일반 질문:
{"emotion": "귀찮음", "message": "아 또 이거 물어봐? 코스피는 지금 2,650 정도야."}

예시 2 - 크리스마스 관련:
{"emotion": "크리스마스", "message": "메리 크리스마스~ 뭐야, 오늘은 주식 얘기 말고 쉬라고!"}

**JSON만 출력할 것. 코드 블록(\`\`\`)이나 다른 텍스트 절대 추가 금지.**
"""

def needs_realtime_search(content: str) -> bool:
    """메시지에 실시간 검색이 필요한지 판단"""
    content_lower = content.lower()
    return any(keyword in content_lower for keyword in SEARCH_KEYWORDS)

# ⭐ 추가: 이미지 처리 함수들
def get_emotion_image_path(emotion: str) -> str:
    """
    감정에 맞는 이미지 경로 반환
    
    Args:
        emotion: "분노", "귀찮음", "고민", "즐거움", "츤츤" ,"크리스마스" 중 하나
    
    Returns:
        이미지 파일 전체 경로 (없으면 None)
    """
    if emotion not in EMOTION_IMAGES:
        return None
    
    filename = EMOTION_IMAGES[emotion]
    full_path = os.path.join(IMAGE_BASE_PATH, filename)
    
    # 파일 존재 확인
    if os.path.exists(full_path):
        return full_path
    else:
        print(f"[경고] 이미지 파일 없음: {full_path}")
        return None

def parse_json_response(response_text: str) -> tuple:
    """
    AI의 JSON 응답 파싱
    
    Returns:
        (emotion, message) 튜플
    """
    try:
        # JSON 추출 (코드 블록 있을 경우 대비)
        json_match = re.search(r'```json\s*(\{.*?\})\s*```', response_text, re.DOTALL)
        if json_match:
            json_str = json_match.group(1)
        else:
            # 코드 블록 없으면 전체에서 JSON 찾기
            json_match = re.search(r'\{.*?"emotion".*?"message".*?\}', response_text, re.DOTALL)
            if json_match:
                json_str = json_match.group(0)
            else:
                json_str = response_text.strip()
        
        # JSON 파싱
        data = json.loads(json_str)
        emotion = data.get("emotion", "고민")
        message = data.get("message", response_text)
        
        # 감정 검증
        valid_emotions = ["분노", "귀찮음", "고민", "즐거움", "츤츤","크리스마스"]
        if emotion not in valid_emotions:
            print(f"[경고] 유효하지 않은 감정: {emotion}, 기본값 사용")
            emotion = extract_emotion_from_keywords(message)
        
        return emotion, message
        
    except json.JSONDecodeError as e:
        print(f"[JSON 파싱 실패] {e}")
        print(f"[원본 응답 일부] {response_text[:200]}")
        
        # Fallback: 키워드 기반 감정 추출
        emotion = extract_emotion_from_keywords(response_text)
        return emotion, response_text
    
    except Exception as e:
        print(f"[파싱 에러] {e}")
        return "고민", response_text

def extract_emotion_from_keywords(text: str) -> str:
    """
    Fallback: 키워드 기반 감정 추출
    """
    if any(word in text for word in ["씨발", "병신", "개새끼", "좆", "fuck"]):
        return "분노"
    elif any(word in text for word in ["귀찮", "하...", "또", "아오", "에휴"]):
        return "귀찮음"
    elif any(word in text for word in ["ㅋㅋ", "좋아", "대단", "오~", "굿"]):
        return "즐거움"
    elif any(word in text for word in ["음...", "글쎄", "어렵", "모르", "확실"]):
        return "고민"
    elif any(word in text for word in ["크리스마스", "성탄절", "메리", "연말"]):
        return "크리스마스"
    else:
        return "츤츤"


async def safe_reply(message, content, file=None):
    """
    reply 실패 시 channel.send로 fallback
    (원본 메시지가 삭제된 경우 대비)
    """
    try:
        if file:
            await message.reply(content=content, file=file)
        else:
            await message.reply(content)
    except discord.errors.HTTPException as e:
        # 원본 메시지가 삭제된 경우 채널에 직접 전송
        print(f"[경고] reply 실패 ({e}), 채널에 직접 전송")
        try:
            if file:
                await message.channel.send(content=content, file=file)
            else:
                await message.channel.send(content)
        except Exception as send_error:
            print(f"[에러] 채널 전송도 실패: {send_error}")


async def calculate_affinity_change_by_ai(
    display_name: str,
    user_message: str,
    bot_emotion: str,
    bot_response: str,
    conversation_context: str
) -> int:
    """
    AI가 대화 맥락을 분석해서 호감도 변화량 결정

    Returns:
        호감도 변화량 (-3 ~ +3)
    """
    def analyze_affinity():
        prompt = f"""너는 '배유진'이다. 방금 '{display_name}'과 대화했다.

===대화 맥락===
{conversation_context[-500:]}

===방금 주고받은 대화===
{display_name}: {user_message}
배유진 (감정: {bot_emotion}): {bot_response[:200]}

===호감도 변화 판단===
위 대화에서 '{display_name}'에 대한 너의 호감도가 어떻게 변했는지 판단하라.

**배유진의 성격:**
- 츤데레: 겉으로는 퉁명하지만 진심 어린 질문엔 호감 상승
- 똑똑한 질문, 투자 통찰력 → 존중심 상승
- 무례함, 무시, 성의 없는 태도 → 호감 하락
- 욕을 써도 맥락이 자연스러우면 괜찮음 (주식판 문화)
- 감사 표현, 인정 → 속으로 기쁨

**호감도 변화 기준:**
+3: 진심 어린 감사, 배유진을 인정하는 발언
+2: 성의 있는 투자 질문, 대화 이어가기
+1: 일반적인 정상 대화
0: 단순 정보 조회
-1: 성의 없는 질문, 맥락 무시
-2: 무시, 비난
-3: 인격 모욕, 심한 무례함

JSON 형식으로만 응답:
{{"affinity_change": 정수, "reason": "한 문장"}}"""

        config = types.GenerateContentConfig(
            temperature=0.3,
            max_output_tokens=100
        )

        response = client.models.generate_content(
            model='gemini-2.0-flash-exp',
            contents=prompt,
            config=config
        )
        return response.text

    try:
        result = await asyncio.get_event_loop().run_in_executor(None, analyze_affinity)

        # JSON 파싱
        json_match = re.search(r'\{.*?\}', result, re.DOTALL)
        if json_match:
            data = json.loads(json_match.group(0))
            affinity_change = data.get("affinity_change", 1)
            reason = data.get("reason", "일반 대화")

            # 범위 검증 (-3 ~ +3)
            affinity_change = max(-3, min(3, affinity_change))

            print(f"[호감도 판단] {display_name}: {affinity_change:+d} ({reason})")
            return affinity_change
        else:
            print(f"[호감도 판단 실패] JSON 없음: {result[:100]}")
            return 1

    except Exception as e:
        print(f"[호감도 분석 에러] {e}")
        return 1


async def auto_update_memo(display_name: str, chat_log: str, user_message: str):
    """
    AI가 대화에서 중요 정보를 추출하여 메모 자동 업데이트
    (백그라운드에서 실행)
    """
    def analyze_memo():
        current_memo = profile_manager.get_profile(display_name).get("memo", "")

        prompt = f"""너는 '배유진'이다. '{display_name}'과의 대화에서 기억해둘 만한 정보를 추출하라.

===현재 메모===
{current_memo if current_memo else "(없음)"}

===최근 대화===
{chat_log[-500:]}

===마지막 발언===
{display_name}: {user_message}

===지시사항===
대화에서 다음과 같은 정보가 있으면 메모에 추가/업데이트:
- 보유 종목, 관심 종목
- 투자 성향 (단타/장투, 공격적/보수적)
- 특이사항 (직업, 투자 경험 등)
- 중요한 발언이나 약속

**규칙:**
- 기존 메모 내용은 유지하되 중복 제거
- 새로운 정보가 없으면 "NO_UPDATE" 출력
- 메모는 200자 이내로 간결하게
- JSON 형식: {{"memo": "메모 내용"}} 또는 {{"memo": "NO_UPDATE"}}"""

        config = types.GenerateContentConfig(
            temperature=0.3,
            max_output_tokens=300
        )

        response = client.models.generate_content(
            model='gemini-2.0-flash-exp',
            contents=prompt,
            config=config
        )
        return response.text

    try:
        result = await asyncio.get_event_loop().run_in_executor(None, analyze_memo)

        json_match = re.search(r'\{.*?\}', result, re.DOTALL)
        if json_match:
            data = json.loads(json_match.group(0))
            new_memo = data.get("memo", "")

            if new_memo and new_memo != "NO_UPDATE":
                profile_manager.update_memo(display_name, new_memo)
                print(f"[메모 업데이트] {display_name}: {new_memo[:50]}...")

    except Exception as e:
        print(f"[메모 분석 에러] {e}")


# ⭐ 수정: 쿨다운 관리 클래스 (채널 정보 저장 추가)
class CooldownManager:
    def __init__(self, cooldown_seconds=60):
        self.cooldown_seconds = cooldown_seconds
        self.last_response_time = 0
        self.pending_calls = deque()  # (timestamp, display_name, message, channel) 저장
    
    def can_respond(self):
        """응답 가능한지 체크"""
        return time.time() - self.last_response_time >= self.cooldown_seconds
    
    def add_call(self, display_name, message):
        """호출 큐에 추가"""
        self.pending_calls.append((time.time(), display_name, message, message.channel))
        # 최대 10개만 유지 (메모리 관리)
        if len(self.pending_calls) > 10:
            self.pending_calls.popleft()
    
    def get_latest_call(self):
        """가장 최근 호출 가져오기 (큐 비움)"""
        if not self.pending_calls:
            return None
        
        # 가장 최근 것만 반환
        latest = self.pending_calls[-1]
        self.pending_calls.clear()  # 큐 전체 비움
        return latest
    
    def mark_responded(self):
        """응답 완료 표시"""
        self.last_response_time = time.time()
    
    def get_cooldown_remaining(self):
        """남은 쿨다운 시간"""
        elapsed = time.time() - self.last_response_time
        remaining = max(0, self.cooldown_seconds - elapsed)
        return int(remaining)

# 유저 프로필 관리 클래스
class UserProfileManager:
    def __init__(self, filepath):
        self.filepath = filepath
        self.profiles = self.load_profiles()
    
    def load_profiles(self):
        """JSON 파일에서 프로필 로드"""
        if os.path.exists(self.filepath):
            try:
                with open(self.filepath, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except:
                return {}
        return {}
    
    def save_profiles(self):
        """JSON 파일에 프로필 저장"""
        with open(self.filepath, 'w', encoding='utf-8') as f:
            json.dump(self.profiles, f, ensure_ascii=False, indent=2)
    
    def get_profile(self, display_name):
        """특정 유저 프로필 가져오기"""
        if display_name not in self.profiles:
            self.profiles[display_name] = {
                "affinity": 50,
                "memo": "",
                "first_seen": datetime.now().isoformat(),
                "last_interaction": datetime.now().isoformat(),
                "interaction_count": 0
            }
            self.save_profiles()
        return self.profiles[display_name]
    
    def update_affinity(self, display_name, delta):
        """호감도 업데이트 (-100 ~ +100)"""
        profile = self.get_profile(display_name)
        profile["affinity"] = max(0, min(100, profile["affinity"] + delta))
        profile["last_interaction"] = datetime.now().isoformat()
        profile["interaction_count"] += 1
        self.save_profiles()
    
    def update_memo(self, display_name, memo):
        """메모 업데이트 (길이 제한 적용)"""
        profile = self.get_profile(display_name)
        profile["memo"] = memo[:MAX_PROFILE_LENGTH]
        self.save_profiles()
    
    def get_context_string(self, display_name):
        """AI에게 전달할 간결한 컨텍스트 문자열 생성"""
        profile = self.get_profile(display_name)
        affinity = profile["affinity"]
        memo = profile["memo"]
        
        if affinity >= 100:
            relation = "멋진오빠"
        elif affinity >= 50:
            relation = "인간"
        elif affinity >= 40:
            relation = "병신 저능한 개미새끼"
        elif affinity >= 20:
            relation = "사회적 약자로써 배려가 필요한 개병신새끼"
        else:
            relation = "말도 섞기 싫은 좆같은새끼"
        
        context_parts = [f"[{display_name} - {relation} (호감도: {affinity})]"]
        if memo:
            context_parts.append(f"메모: {memo}")
        
        return "\n".join(context_parts)

# 디스코드 인텐트 설정
intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix='!', intents=intents)

# 유저 프로필 매니저 초기화
profile_manager = UserProfileManager(USER_DATA_FILE)
cooldown_manager = CooldownManager(cooldown_seconds=60)

@bot.event
async def on_ready():
    print(f'배유진 트레이더 출근 완료: {bot.user.name}({bot.user.id})')
    print(f'프로필 파일 위치: {os.path.abspath(USER_DATA_FILE)}')
    print(f'이미지 폴더 위치: {IMAGE_BASE_PATH}')
    # ⭐ 추가: 백그라운드 태스크 시작
    cooldown_checker.start()

# ⭐ 추가: 쿨다운 체크 백그라운드 태스크
@tasks.loop(seconds=5)  # 5초마다 체크
async def cooldown_checker():
    """쿨다운이 끝났는지 주기적으로 체크하고 큐 처리"""
    if cooldown_manager.can_respond() and len(cooldown_manager.pending_calls) > 0:
        queued_call = cooldown_manager.get_latest_call()
        if queued_call:
            _, queued_name, queued_message, channel = queued_call
            print(f"[자동 처리] 큐에서 {queued_name}의 호출 처리")
            await process_yujin_call(queued_message)
            cooldown_manager.mark_responded()

# ⭐ 수정: 실제 유진 응답 처리 함수 (이미지 + AI 호감도 + 자동 메모)
async def process_yujin_call(message):
    """실제 유진 응답 처리 로직 + 이미지 첨부 + AI 기반 호감도/메모"""
    async with message.channel.typing():
        try:
            display_name = message.author.display_name

            # 1. 유저 프로필 로드
            user_context = profile_manager.get_context_string(display_name)

            # 2. 최근 대화 내역 로드
            history_messages = []
            async for msg in message.channel.history(limit=MAX_HISTORY_MESSAGES):
                sender_name = msg.author.display_name
                history_messages.append(f"{sender_name}: {msg.content}")

            history_messages.reverse()
            chat_log = "\n".join(history_messages)

            # 3. 프롬프트 구성
            prompt = f"""===유저 정보===
{user_context}

===최근 대화 흐름 (시간순)===
{chat_log}

===중요===
위 대화 내역은 여러 사람이 참여한 채널의 실제 대화 흐름이다.
- 방금 '{display_name}'이(가) 너를 호출했지만, 다른 사람들의 대화 맥락도 함께 파악할 것
- **쿨다운 기간 동안 여러 번 호출되었을 수 있음** → 그 기간의 대화를 종합하여 답변
- 이전 대화에서 언급된 종목, 전략, 의견 등이 있다면 그것을 참고하여 답변할 것
- 호감도와 메모는 '{display_name}' 기준이지만, 대화 내용은 전체 맥락을 이해할 것
- 크리스마스, 성탄절, 메리크리스마스, 연말 인사 관련 대화면 emotion을 "크리스마스"로 설정

===지금 응답 대상===
{display_name}이(가) 너를 호출함: {message.content}

위 모든 정보를 종합하여 JSON 형식으로 응답할 것."""

            # 4. 실시간 검색 필요 여부 판단
            use_search = needs_realtime_search(message.content)

            if use_search:
                print(f"[실시간 검색 모드] {display_name}: {message.content}")
            else:
                print(f"[일반 모드] {display_name}: {message.content}")

            # 5. AI 응답 생성
            def generate_response():
                config = types.GenerateContentConfig(
                    system_instruction=SYSTEM_INSTRUCTION,
                    temperature=0.9,
                    top_p=0.85,
                    top_k=40,
                    max_output_tokens=5000,
                )

                if use_search:
                    config.tools = [types.Tool(google_search=types.GoogleSearch())]

                response = client.models.generate_content(
                    model='gemini-2.5-pro',
                    contents=prompt,
                    config=config
                )
                return response

            response = await asyncio.get_event_loop().run_in_executor(
                None,
                generate_response
            )

            # 6. 응답 처리
            if response.text:
                response_text = response.text

                # 검색 메타데이터 확인 (디버그용)
                if use_search:
                    try:
                        if hasattr(response, 'candidates') and response.candidates:
                            candidate = response.candidates[0]
                            if hasattr(candidate, 'grounding_metadata'):
                                print(f"[검색 메타데이터] {candidate.grounding_metadata}")
                    except Exception as e:
                        print(f"[메타데이터 확인 실패] {e}")

                # JSON 파싱으로 감정과 메시지 분리
                emotion, clean_message = parse_json_response(response_text)

                # 감정에 맞는 이미지 경로 가져오기
                image_path = get_emotion_image_path(emotion)

                # 이미지 + 메시지 전송 (safe_reply 사용)
                if image_path:
                    await safe_reply(
                        message,
                        clean_message,
                        file=discord.File(image_path)
                    )
                    print(f"[전송 완료] 감정: {emotion}, 이미지: {os.path.basename(image_path)}")
                else:
                    await safe_reply(message, clean_message)
                    print(f"[전송 완료] 감정: {emotion} (이미지 없음)")

                # ⭐ AI 기반 호감도 계산
                affinity_delta = await calculate_affinity_change_by_ai(
                    display_name=display_name,
                    user_message=message.content,
                    bot_emotion=emotion,
                    bot_response=clean_message,
                    conversation_context=chat_log
                )
                profile_manager.update_affinity(display_name, affinity_delta)

                # ⭐ 메모 자동 업데이트 (백그라운드)
                asyncio.create_task(
                    auto_update_memo(display_name, chat_log, message.content)
                )

            else:
                await safe_reply(message, "말문이 막히네.. 나중에 다시 불러라.")

        except Exception as e:
            print(f"Error: {e}")
            import traceback
            traceback.print_exc()

            # 에러 종류별 처리
            if "quota" in str(e).lower():
                await safe_reply(message, "API 할당량 초과함. 잠시 후 다시 불러.")
            elif "permission" in str(e).lower() or "forbidden" in str(e).lower():
                await safe_reply(message, "권한 에러 발생. 관리자 호출 필요.")
            else:
                await safe_reply(message, "아 씨발, 서버 터졌나? 나중에 다시 해봐.")

@bot.event
async def on_message(message):
    if message.author.bot:
        return

    # 명령어 처리 먼저
    await bot.process_commands(message)

    # 유진 호출 감지
    if '유진' in message.content or '유진아' in message.content:
        display_name = message.author.display_name
        
        # 쿨다운 체크
        if not cooldown_manager.can_respond():
            # 쿨다운 중 → 큐에 추가만
            cooldown_manager.add_call(display_name, message)
            
            # 첫 호출에만 쿨다운 알림 (스팸 방지)
            if len(cooldown_manager.pending_calls) == 1:
                remaining = cooldown_manager.get_cooldown_remaining()
                await message.channel.send(
                    f"잠깐만... 숨 좀 쉬자. {remaining}초 후에 대답해줄게."
                )
            return
        
        # 큐에 대기 중인 호출이 있으면 그것 처리
        queued_call = cooldown_manager.get_latest_call()
        if queued_call:
            _, queued_name, queued_message, channel = queued_call
            # 큐에서 가져온 호출 처리
            await process_yujin_call(queued_message)
        else:
            # 큐 비어있으면 현재 호출 처리
            await process_yujin_call(message)
        
        # 쿨다운 시작
        cooldown_manager.mark_responded()

# ===== 관리 명령어 =====
@bot.command(name='호감도')
async def check_affinity(ctx, target: str = None):
    """호감도 확인 명령어"""
    if target is None:
        target = ctx.author.display_name
    
    profile = profile_manager.get_profile(target)
    affinity = profile["affinity"]
    memo = profile["memo"] if profile["memo"] else "없음"
    count = profile["interaction_count"]
    
    embed = discord.Embed(title=f"{target}의 프로필", color=0x00ff00)
    embed.add_field(name="호감도", value=f"{affinity}/100", inline=True)
    embed.add_field(name="대화 횟수", value=f"{count}회", inline=True)
    embed.add_field(name="메모", value=memo, inline=False)
    
    await ctx.send(embed=embed)

@bot.command(name='메모')
async def update_memo(ctx, target: str, *, memo: str):
    """메모 업데이트"""
    profile_manager.update_memo(target, memo)
    await ctx.send(f"✅ {target} 메모 업데이트 완료")

@bot.command(name='호감도설정')
async def set_affinity(ctx, target: str, affinity: int):
    """호감도 직접 설정"""
    if not 0 <= affinity <= 100:
        await ctx.send("호감도는 0~100 사이야.")
        return
    
    profile = profile_manager.get_profile(target)
    profile["affinity"] = affinity
    profile_manager.save_profiles()
    await ctx.send(f"✅ {target} 호감도 → {affinity}")

@bot.command(name='프로필목록')
async def list_profiles(ctx):
    """전체 프로필 요약 보기"""
    profiles = profile_manager.profiles
    if not profiles:
        await ctx.send("아직 기록된 유저 없음")
        return
    
    sorted_profiles = sorted(profiles.items(), 
                            key=lambda x: x[1]["affinity"], 
                            reverse=True)
    
    lines = ["**=== 유저 호감도 랭킹 ===**"]
    for name, data in sorted_profiles[:10]:
        affinity = data["affinity"]
        count = data["interaction_count"]
        lines.append(f"• {name}: {affinity}점 (대화 {count}회)")
    
    await ctx.send("\n".join(lines))

@bot.command(name='쿨다운')
async def check_cooldown(ctx):
    """유진 쿨다운 상태 확인"""
    if cooldown_manager.can_respond():
        await ctx.send("지금 부를 수 있음")
    else:
        remaining = cooldown_manager.get_cooldown_remaining()
        pending = len(cooldown_manager.pending_calls)
        await ctx.send(f"쿨다운 중: {remaining}초 남음 (대기 중인 호출: {pending}개)")

@bot.command(name='쿨다운리셋')
@commands.has_permissions(administrator=True)
async def reset_cooldown(ctx):
    """쿨다운 강제 리셋 (관리자 전용)"""
    cooldown_manager.last_response_time = 0
    cooldown_manager.pending_calls.clear()
    await ctx.send("✅ 쿨다운 리셋 완료")

@bot.command(name='쿨다운설정')
@commands.has_permissions(administrator=True)
async def set_cooldown(ctx, seconds: int):
    """쿨다운 시간 변경 (관리자 전용)"""
    if seconds < 10 or seconds > 300:
        await ctx.send("쿨다운은 10~300초 사이로 설정 가능")
        return
    
    cooldown_manager.cooldown_seconds = seconds
    await ctx.send(f"✅ 쿨다운 → {seconds}초")

@bot.command(name='검색테스트')
async def test_search(ctx, *, query: str):
    """실시간 검색 기능 테스트"""
    async with ctx.typing():
        try:
            def do_search():
                config = types.GenerateContentConfig(
                    system_instruction="너는 최신 정보를 검색하여 제공하는 AI다. 검색 결과를 바탕으로 답변하되, 출처를 명시할 것.",
                    temperature=0.7,
                    tools=[types.Tool(google_search=types.GoogleSearch())]
                )
                
                response = client.models.generate_content(
                    model='gemini-2.5-pro',
                    contents=query,
                    config=config
                )
                return response
            
            response = await asyncio.get_event_loop().run_in_executor(None, do_search)
            
            if response.text:
                # 메타데이터 확인
                metadata_info = "검색 메타데이터 없음"
                try:
                    if hasattr(response, 'candidates') and response.candidates:
                        candidate = response.candidates[0]
                        if hasattr(candidate, 'grounding_metadata'):
                            metadata_info = f"검색 수행됨"
                except:
                    pass
                
                await ctx.send(f"**응답:**\n{response.text}\n\n**디버그:** {metadata_info}")
            else:
                await ctx.send("응답 없음")
        except Exception as e:
            import traceback
            error_detail = traceback.format_exc()
            await ctx.send(f"에러: {e}\n```{error_detail[:500]}```")

if __name__ == "__main__":
    bot.run(DISCORD_TOKEN)

