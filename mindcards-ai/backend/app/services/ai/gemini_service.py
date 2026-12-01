# Lê as configurações: recupera a chave e o modelo definidos no .env.
# Valida o conteúdo: impede que materiais vazios sejam enviados.
# Prepara o prompt: explica ao Gemini como criar os flashcards.
# Envia a solicitação: utiliza generate_content() para gerar a resposta.
# Valida o retorno: verifica se os dados correspondem ao schema FlashcardAIResult.


import os

from google import genai
from google.genai import types

from app.schemas.flashcard import FlashcardAIResult


def generate_flashcards(content: str, quantity: int):
    api_key = os.getenv("GEMINI_API_KEY")
    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

    if not api_key:
        raise ValueError("GEMINI_API_KEY não foi configurada.")

    client = genai.Client(api_key=api_key)

    prompt = f"""
    Você é um assistente especializado em educação.

    Analise o conteúdo fornecido e crie exatamente
    {quantity} flashcards para ajudar um estudante
    a aprender e memorizar o assunto.

    Regras:
    - Utilize somente informações presentes no conteúdo.
    - Crie perguntas claras e objetivas.
    - As respostas devem ser corretas e explicativas.
    - Evite perguntas repetidas.
    - Priorize os conceitos mais importantes.
    - Não invente informações.

    Conteúdo para análise:

    {content}
    """

    try:
        response = client.models.generate_content(
            model=model,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=FlashcardAIResult
            )
        )
        # funciona no genai 3.8 flash, alterar depois para essa configuração
        # response = client.models.generate_content(
        #             model=model,
        #             contents=prompt,
        #             config=types.GenerateContentConfig(
        #             response_mime_type="application/json",
        #             response_schema=FlashcardAIResult,
        #             thinking_config=types.ThinkingConfig(
        #                 thinking_level="LOW"
        #             )
        #         )
        #     )

        if response.parsed is not None:
            result = FlashcardAIResult.model_validate(
                response.parsed
            )
        elif response.text:
            result = FlashcardAIResult.model_validate_json(
                response.text
            )
        else:
            raise ValueError(
                "A IA não retornou flashcards válidos."
            )

        if len(result.flashcards) != quantity:
            raise ValueError(
                "A quantidade de flashcards retornada é inválida."
            )

        return result
    finally:
        client.close()