"""TypeScript tree-sitter S-expression queries for LLM SDK call detection.

Detects calls to: OpenAI, Anthropic, Google, LangChain, and other LLM SDKs.
TypeScript uses different AST node types than Python:
  - call_expression (not call)
  - member_expression (not attribute)
  - property_identifier (not identifier for attribute names)
  - arguments (not argument_list)
"""

TYPESCRIPT_PATTERNS = """
; --- SDK Module Pattern ---
; Matches: openai.completions.create(), anthropic.messages.create()
(call_expression
  function: (member_expression
    object: (member_expression
      object: (identifier) @sdk_module
      property: (property_identifier) @sdk_namespace)
    property: (property_identifier) @method_name)
  (#match? @sdk_module "^(anthropic|openai|genai|cohere|google|mistral|groq|together|bedrock)$")
) @llm_call

; --- Chain Pattern ---
; Matches: *.completions.create(), *.messages.create()
(call_expression
  function: (member_expression
    object: (member_expression
      property: (property_identifier) @chain_part)
    property: (property_identifier) @method_name)
  (#match? @chain_part "^(completions|messages|chat|embeddings|models|images|audio|files)$")
  (#match? @method_name "^(create|list|retrieve|delete|generate|cancel)$")
) @llm_call

; --- Method Pattern ---
; Matches unique LLM method names: generateContent, invoke, complete, sendMessage
(call_expression
  function: (member_expression
    property: (property_identifier) @method_name)
  (#match? @method_name "^(generateContent|generateContentStream|invoke|complete|sendMessage|countTokens|embedContent|invokeModel|chatStream)$")
) @llm_call
"""
