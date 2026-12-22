# Copyright 2021 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#      http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Tests for tink.python.tink.jwt._jwk_set_converter."""

import json

from absl.testing import absltest
from absl.testing import parameterized

from tink.proto import tink_pb2
import tink
from tink import jwt
from tink import secret_key_access


def setUpModule():
  jwt.register_jwt_mac()
  jwt.register_jwt_signature()


ES256_KEYSET = (
    '{"primaryKeyId":282600252,"key":[{"keyData":{'
    '"typeUrl":"type.googleapis.com/google.crypto.tink.JwtEcdsaPublicKey",'
    '"value":"EAEaIBDPI66hjLHvjxmUJ2nyHIBDmdOtQ4gPsvWgYYgZ0gygIiBTEK0rTACpAb97m'
    '+mvtJKAk0q3mHjPcUZm0C4EueDW4Q==",'
    '"keyMaterialType":"ASYMMETRIC_PUBLIC"'
    '},"status":"ENABLED","keyId":282600252,"outputPrefixType":"RAW"}]}')

ES256_JWK_SET = ('{"keys":[{'
                 '"kty":"EC",'
                 '"crv":"P-256",'
                 '"x":"EM8jrqGMse-PGZQnafIcgEOZ061DiA-y9aBhiBnSDKA",'
                 '"y":"UxCtK0wAqQG_e5vpr7SSgJNKt5h4z3FGZtAuBLng1uE",'
                 '"use":"sig","alg":"ES256","key_ops":["verify"]}]}')

ES256_KEYSET_TINK = (
    '{"primaryKeyId":282600252,"key":[{"keyData":{'
    '"typeUrl":"type.googleapis.com/google.crypto.tink.JwtEcdsaPublicKey",'
    '"value":"EAEaIBDPI66hjLHvjxmUJ2nyHIBDmdOtQ4gPsvWgYYgZ0gygIiBTEK0rTACpAb97m'
    '+mvtJKAk0q3mHjPcUZm0C4EueDW4Q==",'
    '"keyMaterialType":"ASYMMETRIC_PUBLIC"'
    '},"status":"ENABLED","keyId":282600252,"outputPrefixType":"TINK"}]}')

ES256_JWK_SET_KID = ('{"keys":[{'
                     '"kty":"EC",'
                     '"crv":"P-256",'
                     '"x":"EM8jrqGMse-PGZQnafIcgEOZ061DiA-y9aBhiBnSDKA",'
                     '"y":"UxCtK0wAqQG_e5vpr7SSgJNKt5h4z3FGZtAuBLng1uE",'
                     '"use":"sig","alg":"ES256","key_ops":["verify"],'
                     '"kid":"ENgjPA"}]}')

ES384_KEYSET = (
    '{"primaryKeyId":456087424,"key":[{"keyData":{'
    '"typeUrl":"type.googleapis.com/google.crypto.tink.JwtEcdsaPublicKey",'
    '"value":"EAIaMQDSjvWihoKGmr4nlDuI/KkvuPvEZr+B4bU0MuXQQXgyNMGApFm2iTeotv7LC'
    'SsG3mQiMEHIMGx4wa+Y8yeJQWMiSpukpPM7jP9GqaykZQQ2GY/NLg/n9+BJtntgvFhG5gWLTg='
    '=","keyMaterialType":"ASYMMETRIC_PUBLIC"'
    '},"status":"ENABLED","keyId":456087424,"outputPrefixType":"RAW"}]}')

ES384_JWK_SET = (
    '{"keys":[{"kty":"EC","crv":"P-384",'
    '"x":"ANKO9aKGgoaavieUO4j8qS-4-8Rmv4HhtTQy5dBBeDI0wYCkWbaJN6i2_ssJKwbeZA",'
    '"y":"QcgwbHjBr5jzJ4lBYyJKm6Sk8zuM_0aprKRlBDYZj80uD-f34Em2e2C8WEbmBYtO",'
    '"use":"sig","alg":"ES384","key_ops":["verify"]}]}')

ES512_KEYSET = (
    '{"primaryKeyId":1570200439,"key":[{"keyData":{'
    '"typeUrl":"type.googleapis.com/google.crypto.tink.JwtEcdsaPublicKey",'
    '"value":"EAMaQgEV3nweRej6Z1/aPTqCkc1tQla5eVI68+qfwR1kB/wXCuYCB5otarhomUt64'
    'Fah/8Tjf0WJHMZyFr86RUitiRQm1SJCATht/NOX8RcbaEr1MaH+0BFTaepvpTzSfQ04C2P8VCo'
    'URB3GeVKk4VQh8O/KLSYfX+58bqEnaZ0G7W9qjHa2ols2",'
    '"keyMaterialType":"ASYMMETRIC_PUBLIC"'
    '},"status":"ENABLED","keyId":1570200439,"outputPrefixType":"RAW"}]}')

ES512_JWK_SET = (
    '{"keys":[{"kty":"EC","crv":"P-521",'
    '"x":"ARXefB5F6PpnX9o9OoKRzW1CVrl5Ujrz6p_BHWQH_BcK5gIHmi1quGiZS3rgVqH_xON_R'
    'YkcxnIWvzpFSK2JFCbV",'
    '"y":"ATht_NOX8RcbaEr1MaH-0BFTaepvpTzSfQ04C2P8VCoURB3GeVKk4VQh8O_KLSYfX-58b'
    'qEnaZ0G7W9qjHa2ols2",'
    '"use":"sig","alg":"ES512","key_ops":["verify"]}]}')

RS256_KEYSET = (
    '{"primaryKeyId":482168993,"key":[{"keyData":{'
    '"typeUrl":"type.googleapis.com/google.crypto.tink.JwtRsaSsaPkcs1PublicKey"'
    ',"value":"EAEagQIAkspk37lGBqXmPPq2CL5KdDeRx7xFiTadpL3jc4nXaqftCtpM6qExfrc2'
    'JLaIsnwpwfGMClfe/alIs2GrT9fpM8oDeCccvC39DzZhsSFnAELggi3hnWNKRLfSV0UJzBI+5h'
    'Z6ifUsv8W8mSHKlsVMmvOfC2P5+l72qTwN6Le3hy6CxFp5s9pw011B7J3PU65sty6GI9sehB2B'
    '/n7nfiWw9YN5++pfwyoitzoMoVKOOpj7fFq88f8ArpC7kR1SBTe20Bt1AmpZDT2Dmfmlb/Q1UF'
    'jj/F3C77NCNQ344ZcAEI42HY+uighy5GdKQRHMoTT1OzyDG90ABjggQqDGW+zXzyIDAQAB",'
    '"keyMaterialType":"ASYMMETRIC_PUBLIC"'
    '},"status":"ENABLED","keyId":482168993,"outputPrefixType":"RAW"}]}')

RS256_JWK_SET = (
    '{"keys":[{"kty":"RSA",'
    '"n":"AJLKZN-5Rgal5jz6tgi-SnQ3kce8RYk2naS943OJ12qn7QraTOqhMX63NiS2iLJ8KcHxj'
    'ApX3v2pSLNhq0_X6TPKA3gnHLwt_Q82YbEhZwBC4IIt4Z1jSkS30ldFCcwSPuYWeon1LL_FvJk'
    'hypbFTJrznwtj-fpe9qk8Dei3t4cugsRaebPacNNdQeydz1OubLcuhiPbHoQdgf5-534lsPWDe'
    'fvqX8MqIrc6DKFSjjqY-3xavPH_AK6Qu5EdUgU3ttAbdQJqWQ09g5n5pW_0NVBY4_xdwu-zQjU'
    'N-OGXABCONh2ProoIcuRnSkERzKE09Ts8gxvdAAY4IEKgxlvs188",'
    '"e":"AQAB","use":"sig","alg":"RS256","key_ops":["verify"]}]}')

RS256_KEYSET_TINK = (
    '{"primaryKeyId":482168993,"key":[{"keyData":{'
    '"typeUrl":"type.googleapis.com/google.crypto.tink.JwtRsaSsaPkcs1PublicKey"'
    ',"value":"EAEagQIAkspk37lGBqXmPPq2CL5KdDeRx7xFiTadpL3jc4nXaqftCtpM6qExfrc2'
    'JLaIsnwpwfGMClfe/alIs2GrT9fpM8oDeCccvC39DzZhsSFnAELggi3hnWNKRLfSV0UJzBI+5h'
    'Z6ifUsv8W8mSHKlsVMmvOfC2P5+l72qTwN6Le3hy6CxFp5s9pw011B7J3PU65sty6GI9sehB2B'
    '/n7nfiWw9YN5++pfwyoitzoMoVKOOpj7fFq88f8ArpC7kR1SBTe20Bt1AmpZDT2Dmfmlb/Q1UF'
    'jj/F3C77NCNQ344ZcAEI42HY+uighy5GdKQRHMoTT1OzyDG90ABjggQqDGW+zXzyIDAQAB",'
    '"keyMaterialType":"ASYMMETRIC_PUBLIC"'
    '},"status":"ENABLED","keyId":482168993,"outputPrefixType":"TINK"}]}')

RS256_JWK_SET_KID = (
    '{"keys":[{"kty":"RSA",'
    '"n":"AJLKZN-5Rgal5jz6tgi-SnQ3kce8RYk2naS943OJ12qn7QraTOqhMX63NiS2iLJ8KcHxj'
    'ApX3v2pSLNhq0_X6TPKA3gnHLwt_Q82YbEhZwBC4IIt4Z1jSkS30ldFCcwSPuYWeon1LL_FvJk'
    'hypbFTJrznwtj-fpe9qk8Dei3t4cugsRaebPacNNdQeydz1OubLcuhiPbHoQdgf5-534lsPWDe'
    'fvqX8MqIrc6DKFSjjqY-3xavPH_AK6Qu5EdUgU3ttAbdQJqWQ09g5n5pW_0NVBY4_xdwu-zQjU'
    'N-OGXABCONh2ProoIcuRnSkERzKE09Ts8gxvdAAY4IEKgxlvs188",'
    '"e":"AQAB","use":"sig","alg":"RS256","key_ops":["verify"],'
    '"kid":"HL1QoQ"}]}')

RS384_KEYSET = (
    '{"primaryKeyId":333504275,"key":[{"keyData":{'
    '"typeUrl":"type.googleapis.com/google.crypto.tink.JwtRsaSsaPkcs1PublicKey"'
    ',"value":"EAIagQMAnlBY5WD7gVQjNKvrS2whLKzt0Eql72B6haZ17eKifNn4S49eGdBy9RLj'
    '/mvHXAbacrngt9fzi0iv/WQ57jUmtO1b/wLt5LYk9APsBYjywDCIe+u9UouikP7c3SBqjjQijZ'
    '50jgYbMY6cL7s2Gx5lI1vlGX3ZExLVYbNoI9VBFAWjSDefd6GugESxXQFnnO3p2GHOKryZLeDH'
    '/KzVacTq2/pVXKVH/9/EQzcLB0oYUljZ4vYQ4HCAcwnUZbirsRwA0350Dz0Mlj+3+9sSAF8FPA'
    '+F/wlIBkPqjJ26b80V5FU4mBTzvYoXGTjkD7+bxH9p28huJSU96P4WdG5PYVwI1VEYwGipkUIp'
    'MWjJ7dXAtmltHzM9vkUt2bsBe9vyJjmRXyoC6mHSJbSyOm9Dd8BENobcUL9h+aBoxruY+mU49k'
    'AHzzeAntn8C+vIrxN+X6N2EU9N8t9BF+mwYiBEsY54wx99RbRrY9yICfPBmQJGwXSxNCXBRrbJ'
    'yxkIVuqvACP5IgMBAAE=",'
    '"keyMaterialType":"ASYMMETRIC_PUBLIC"'
    '},"status":"ENABLED","keyId":333504275,"outputPrefixType":"RAW"}]}')

RS384_JWK_SET = (
    '{"keys":[{"kty":"RSA",'
    '"n":"AJ5QWOVg-4FUIzSr60tsISys7dBKpe9geoWmde3ionzZ-EuPXhnQcvUS4_5rx1wG2nK54'
    'LfX84tIr_1kOe41JrTtW_8C7eS2JPQD7AWI8sAwiHvrvVKLopD-3N0gao40Io2edI4GGzGOnC-'
    '7NhseZSNb5Rl92RMS1WGzaCPVQRQFo0g3n3ehroBEsV0BZ5zt6dhhziq8mS3gx_ys1WnE6tv6V'
    'VylR__fxEM3CwdKGFJY2eL2EOBwgHMJ1GW4q7EcANN-dA89DJY_t_vbEgBfBTwPhf8JSAZD6oy'
    'dum_NFeRVOJgU872KFxk45A-_m8R_advIbiUlPej-FnRuT2FcCNVRGMBoqZFCKTFoye3VwLZpb'
    'R8zPb5FLdm7AXvb8iY5kV8qAuph0iW0sjpvQ3fARDaG3FC_YfmgaMa7mPplOPZAB883gJ7Z_Av'
    'ryK8Tfl-jdhFPTfLfQRfpsGIgRLGOeMMffUW0a2PciAnzwZkCRsF0sTQlwUa2ycsZCFbq'
    'rwAj-Q",'
    '"e":"AQAB","use":"sig","alg":"RS384","key_ops":["verify"]}]}')

RS512_KEYSET = (
    '{"primaryKeyId":705596479,"key":[{"keyData":{'
    '"typeUrl":"type.googleapis.com/google.crypto.tink.JwtRsaSsaPkcs1PublicKey"'
    ',"value":"EAMagQQAkKxZ9IRzF56gh47RXLJzQ6lffcnBmQSwvxUDJ0wHpKZzfAawOn1uidbg'
    'EoQ3XWOgtNvi7QeKLE4GjQa5bY0xdRnu8nKjFcsvH+eu1sV8oVoZ984J5mT1mhwU6nt26p4xKy'
    'eapMhzYYNvKudQjQJ8SbpVOFpEiJ7j0ECMUd4Q8mCUqWsrXYE8+1CcHjprsIxdot+haCARc72R'
    'Bj9cLuBIhJNzlFXNmsYh8yoSiEYr/auRvg/kIlNlnlOK/rJM/jMXbB6FuWdePrtqZ+ce2TVyAR'
    'qjZJ0G0vZcPuvOhgS4LM7/Aeal84ZhIcHladSo/g8pK1eUhnRqRXJpsltwux+1XVJeg2a0FQ0B'
    'N3Ft25uu5jhfvGWXeTkQOR7LbpbxKTI+vumSy9dmY4UrgAG37N8Xj5/NeqBT51L3qE6tk2ZLoO'
    '7yjRjhADK5lnbb4iYWWvWd3kqyv0JVlxfDzjAaYtiduEUIdCe45MGk8DpCn9Lnjlunhm4QyQuf'
    'K8k8UPiBbWNEODI8pjTSEjs0wyMqhegBKAvtVEhr029bg3Lv7YjN9FDvx4usuWGc16bXkTqNgC'
    'K4KzPG7PwV120r6IVGflfpSkd5rrkzDY01fsP0mW57QCHA67bxqLUECr2dAfNzz6ddS9pqXQyX'
    'ZWCyWKcvTFsGrr1oECwDOmW+nUIHGklr9Q0iAwEAAQ==",'
    '"keyMaterialType":"ASYMMETRIC_PUBLIC"'
    '},"status":"ENABLED","keyId":705596479,"outputPrefixType":"RAW"}]}')

RS512_JWK_SET = (
    '{"keys":[{"kty":"RSA",'
    '"n":"AJCsWfSEcxeeoIeO0Vyyc0OpX33JwZkEsL8VAydMB6Smc3wGsDp9bonW4BKEN11joLTb4'
    'u0HiixOBo0GuW2NMXUZ7vJyoxXLLx_nrtbFfKFaGffOCeZk9ZocFOp7duqeMSsnmqTIc2GDbyr'
    'nUI0CfEm6VThaRIie49BAjFHeEPJglKlrK12BPPtQnB46a7CMXaLfoWggEXO9kQY_XC7gSISTc'
    '5RVzZrGIfMqEohGK_2rkb4P5CJTZZ5Tiv6yTP4zF2wehblnXj67amfnHtk1cgEao2SdBtL2XD7'
    'rzoYEuCzO_wHmpfOGYSHB5WnUqP4PKStXlIZ0akVyabJbcLsftV1SXoNmtBUNATdxbdubruY4X'
    '7xll3k5EDkey26W8SkyPr7pksvXZmOFK4ABt-zfF4-fzXqgU-dS96hOrZNmS6Du8o0Y4QAyuZZ'
    '22-ImFlr1nd5Ksr9CVZcXw84wGmLYnbhFCHQnuOTBpPA6Qp_S545bp4ZuEMkLnyvJPFD4gW1jR'
    'DgyPKY00hI7NMMjKoXoASgL7VRIa9NvW4Ny7-2IzfRQ78eLrLlhnNem15E6jYAiuCszxuz8Fdd'
    'tK-iFRn5X6UpHea65Mw2NNX7D9Jlue0AhwOu28ai1BAq9nQHzc8-nXUvaal0Ml2VgslinL0xbB'
    'q69aBAsAzplvp1CBxpJa_UN",'
    '"e":"AQAB","use":"sig","alg":"RS512","key_ops":["verify"]}]}')

PRIVATEKEY_KEYSET = (
    '{"primaryKeyId":152493399,"key":[{"keyData":{'
    '"typeUrl":"type.googleapis.com/google.crypto.tink.JwtEcdsaPrivateKey",'
    '"value":"EkYQARogaHkaakArEB51RyZ236S5x3BxaNTFycWuXIGZF8adZ2UiIFlZT7MFogZ'
    '8ARbS1URIAPcpw8A0g2uwAHRkBqGUiCU2GiBI4jtU/59Zajohgeezi2BXB13O8IJh8V3b0it'
    'q5zyy5Q==",'
    '"keyMaterialType":"ASYMMETRIC_PRIVATE"'
    '},"status":"ENABLED","keyId":152493399,"outputPrefixType":"RAW"}]}')

KEYSET_WITH_DISABLED_KEY = (
    '{"primaryKeyId":282600252,"key":['
    '{"keyData":{'
    '"typeUrl":"type.googleapis.com/google.crypto.tink.JwtEcdsaPublicKey",'
    '"value":"EAEaIBDPI66hjLHvjxmUJ2nyHIBDmdOtQ4gPsvWgYYgZ0gygIiBTEK0rTACpAb97m'
    '+mvtJKAk0'
    'q3mHjPcUZm0C4EueDW4Q==",'
    '"keyMaterialType":"ASYMMETRIC_PUBLIC"'
    '},"status":"ENABLED","keyId":282600252,"outputPrefixType":"RAW"},'
    '{"keyData":{'
    '"typeUrl":"type.googleapis.com/google.crypto.tink.JwtRsaSsaPkcs1PublicKey"'
    ','
    '"value":"EAEagQIAkspk37lGBqXmPPq2CL5KdDeRx7xFiTadpL3jc4nXaqftCtpM6qExfrc2J'
    'LaIsnwpwfGMClfe/alIs2GrT9fpM8oDeCccvC39DzZhsSFnAELggi3hnWNKRLfSV0UJzBI+5hZ'
    '6ifUsv8W8mSHKlsVMmvOfC2P5+l72qTwN6Le3hy6CxFp5s9pw011B7J3PU65sty6GI9sehB2B/'
    'n7nfiWw9YN5++pfwyoitzoMoVKOOpj7fFq88f8ArpC7kR1SBTe20Bt1AmpZDT2Dmfmlb/Q1UFj'
    'j/F3C77NCNQ344ZcAEI42HY+uighy5GdKQRHMoTT1OzyDG90ABjggQqDGW+zXzyIDAQAB",'
    '"keyMaterialType":"ASYMMETRIC_PUBLIC"'
    '},"status":"DISABLED","keyId":482168993,"outputPrefixType":"RAW"}]}')

PS256_KEYSET = (
    '{"primaryKeyId":1508587714,"key":[{"keyData":{'
    '"typeUrl":"type.googleapis.com/google.crypto.tink.JwtRsaSsaPssPublicKey",'
    '"value":"EAEagQMAj7Eud2n5G11qsdtjpgGWjW4cAKalSE1atm7d+Cp8biRX9wbmLJRMUvoO2'
    'j7Sp9Szx1TMmksY2Ugf/7+Nv9fY7vBbmxOiBQVTvikWn0FgPwhFTXTz+9fhGjM6E6sdSOUzjM6'
    'nsPulKqOQ8Aed+TLIlgvwuSTF4B5d6QkZWBymq7My6vV+epzWnoLpVDzCHh+c35r81Pyrj6tiT'
    'PQzPLN2ixeanclMjx8deNwlak3vwBdMDgwQ63rVCo2eWDS/BYK4rG22luSTDVfQVHU1NXlwXEn'
    'b/eONFSF6ZbD6JXFMT3uHT4okTOrX4Kd34stbPIUtZFUy3XiSeCGtghBXLMf/ge113Q9WDJ+RN'
    '1Xa4vgHJCO0+VO+cAugVkiu9UgsPP8o/r7tA2aP/Ps8EHYa1IaZg75vnrMZPvsTH7WG2SjSgW9'
    'GLLsbNJLFFqLFMwPuZPe8BbgvimPdStXasX/PN6DLKoK2PaT0I+iLK9mRi1Z4OjFbl9KAZXXEl'
    'hAQTzrEI2adIgMBAAE=",'
    '"keyMaterialType":"ASYMMETRIC_PUBLIC"'
    '},"status":"ENABLED","keyId":1508587714,"outputPrefixType":"RAW"}]}')

PS256_JWK_SET = (
    '{"keys":[{"kty":"RSA",'
    '"n":"AI-xLndp-RtdarHbY6YBlo1uHACmpUhNWrZu3fgqfG4kV_cG5iyUTFL6Dto-0qfUs8dUz'
    'JpLGNlIH_-_jb_X2O7wW5sTogUFU74pFp9BYD8IRU108_vX4RozOhOrHUjlM4zOp7D7pSqjkPA'
    'HnfkyyJYL8LkkxeAeXekJGVgcpquzMur1fnqc1p6C6VQ8wh4fnN-a_NT8q4-rYkz0MzyzdosXm'
    'p3JTI8fHXjcJWpN78AXTA4MEOt61QqNnlg0vwWCuKxttpbkkw1X0FR1NTV5cFxJ2_3jjRUhemW'
    'w-iVxTE97h0-KJEzq1-Cnd-LLWzyFLWRVMt14knghrYIQVyzH_4Htdd0PVgyfkTdV2uL4ByQjt'
    'PlTvnALoFZIrvVILDz_KP6-7QNmj_z7PBB2GtSGmYO-b56zGT77Ex-1htko0oFvRiy7GzSSxRa'
    'ixTMD7mT3vAW4L4pj3UrV2rF_zzegyyqCtj2k9CPoiyvZkYtWeDoxW5fSgGV1xJYQEE86xCNmn'
    'Q",'
    '"e":"AQAB","use":"sig","alg":"PS256","key_ops":["verify"]}]}')

PS256_KEYSET_TINK = (
    '{"primaryKeyId":1508587714,"key":[{"keyData":{'
    '"typeUrl":"type.googleapis.com/google.crypto.tink.JwtRsaSsaPssPublicKey",'
    '"value":"EAEagQMAj7Eud2n5G11qsdtjpgGWjW4cAKalSE1atm7d+Cp8biRX9wbmLJRMUvoO2'
    'j7Sp9Szx1TMmksY2Ugf/7+Nv9fY7vBbmxOiBQVTvikWn0FgPwhFTXTz+9fhGjM6E6sdSOUzjM6'
    'nsPulKqOQ8Aed+TLIlgvwuSTF4B5d6QkZWBymq7My6vV+epzWnoLpVDzCHh+c35r81Pyrj6tiT'
    'PQzPLN2ixeanclMjx8deNwlak3vwBdMDgwQ63rVCo2eWDS/BYK4rG22luSTDVfQVHU1NXlwXEn'
    'b/eONFSF6ZbD6JXFMT3uHT4okTOrX4Kd34stbPIUtZFUy3XiSeCGtghBXLMf/ge113Q9WDJ+RN'
    '1Xa4vgHJCO0+VO+cAugVkiu9UgsPP8o/r7tA2aP/Ps8EHYa1IaZg75vnrMZPvsTH7WG2SjSgW9'
    'GLLsbNJLFFqLFMwPuZPe8BbgvimPdStXasX/PN6DLKoK2PaT0I+iLK9mRi1Z4OjFbl9KAZXXEl'
    'hAQTzrEI2adIgMBAAE=",'
    '"keyMaterialType":"ASYMMETRIC_PUBLIC"'
    '},"status":"ENABLED","keyId":1508587714,"outputPrefixType":"TINK"}]}')

PS256_JWK_SET_KID = (
    '{"keys":[{"kty":"RSA",'
    '"n":"AI-xLndp-RtdarHbY6YBlo1uHACmpUhNWrZu3fgqfG4kV_cG5iyUTFL6Dto-0qfUs8dUz'
    'JpLGNlIH_-_jb_X2O7wW5sTogUFU74pFp9BYD8IRU108_vX4RozOhOrHUjlM4zOp7D7pSqjkPA'
    'HnfkyyJYL8LkkxeAeXekJGVgcpquzMur1fnqc1p6C6VQ8wh4fnN-a_NT8q4-rYkz0MzyzdosXm'
    'p3JTI8fHXjcJWpN78AXTA4MEOt61QqNnlg0vwWCuKxttpbkkw1X0FR1NTV5cFxJ2_3jjRUhemW'
    'w-iVxTE97h0-KJEzq1-Cnd-LLWzyFLWRVMt14knghrYIQVyzH_4Htdd0PVgyfkTdV2uL4ByQjt'
    'PlTvnALoFZIrvVILDz_KP6-7QNmj_z7PBB2GtSGmYO-b56zGT77Ex-1htko0oFvRiy7GzSSxRa'
    'ixTMD7mT3vAW4L4pj3UrV2rF_zzegyyqCtj2k9CPoiyvZkYtWeDoxW5fSgGV1xJYQEE86xCNmn'
    'Q",'
    '"e":"AQAB","use":"sig","alg":"PS256","key_ops":["verify"],'
    '"kid":"Wes4wg"}]}')

PS384_KEYSET = (
    '{"primaryKeyId":1042230435,"key":[{"keyData":{'
    '"typeUrl":"type.googleapis.com/google.crypto.tink.JwtRsaSsaPssPublicKey",'
    '"value":"EAIagQMAv6a0OergWYmY1k6l6vx6Of5+RxCeeQ9jMTXQyvO0GCgMDExxtqVS8S25e'
    'hZ5LNDIiGjhE3v2++D7QEjnzOC5UqI1ZwPxUBSrOaf5oDbJ9vBc2c7wDyJhRV8UobQSpzunD4k'
    'XypVhytjwRdiP61vG0C/eL0x+LijtM/XVee1Y+5mWrypVrB6EHKtdkMx2WIYNpsFOForFrr6Jz'
    'LbWfDRWoqbCXKYivnw+CSE38ddW1XsrAT76E2Vf+womuwyBbkjLaiWvNxNFBTap2IaBLKAni6x'
    '7pqYCeu1n9eMUi41oz9QM8xfOvpH+wubc2PjwyTsb1FDTLnhV36tQLTVGdQdCDMF2Z8Agrnio3'
    'n1SFjSbYgFyVtpCwFKM2Z0zfO7k9jVbYYkzglzkJfp/lQrsuWqe4CVJjFE1H4BxcU7L0j8755k'
    'GJI08h1b7LPgqJcPgtHjcqbxHFU2yOf7mNGlW7YTnoQBO0StzQUk7kEw3X0+niEwX/L8j'
    'qW4YMbxrGdAfkTnPIgMBAAE=",'
    '"keyMaterialType":"ASYMMETRIC_PUBLIC"'
    '},"status":"ENABLED","keyId":1042230435,"outputPrefixType":"RAW"}]}')

PS384_JWK_SET = (
    '{"keys":[{"kty":"RSA",'
    '"n":"AL-mtDnq4FmJmNZOper8ejn-fkcQnnkPYzE10MrztBgoDAxMcbalUvEtuXoWeSzQyIho4'
    'RN79vvg-0BI58zguVKiNWcD8VAUqzmn-aA2yfbwXNnO8A8iYUVfFKG0Eqc7pw-JF8qVYcrY8EX'
    'Yj-tbxtAv3i9Mfi4o7TP11XntWPuZlq8qVawehByrXZDMdliGDabBThaKxa6-icy21nw0VqKmw'
    'lymIr58PgkhN_HXVtV7KwE--hNlX_sKJrsMgW5Iy2olrzcTRQU2qdiGgSygJ4use6amAnrtZ_X'
    'jFIuNaM_UDPMXzr6R_sLm3Nj48Mk7G9RQ0y54Vd-rUC01RnUHQgzBdmfAIK54qN59UhY0m2IBc'
    'lbaQsBSjNmdM3zu5PY1W2GJM4Jc5CX6f5UK7LlqnuAlSYxRNR-AcXFOy9I_O-eZBiSNPIdW-yz'
    '4KiXD4LR43Km8RxVNsjn-5jRpVu2E56EATtErc0FJO5BMN19Pp4hMF_y_I6luGDG8axnQH5E5z'
    'w",'
    '"e":"AQAB","use":"sig","alg":"PS384","key_ops":["verify"]}]}')

PS512_KEYSET = (
    '{"primaryKeyId":257081135,"key":[{"keyData":{'
    '"typeUrl":"type.googleapis.com/google.crypto.tink.JwtRsaSsaPssPublicKey",'
    '"value":"EAMagQQAnOUQvBwNRgeI3zlzIhVo4NzFVCsQn9hd2EIclz6cWBRMFr4EX5lXLK0St'
    'SIB7EQP4ciHa+vr59sOgMFMC2kiXRUXNtl99QhGwH0YjbWeDC50PKEAjH1hhhPgSw2dFcUVs4j'
    'bScDrwNn1sQ8rkgSNczvQNpV1MtBhS/CC1PxVF88JaejG2zr+unoFlw7xnqxBWMzNrMHZHwqga'
    '2vL3inSbvA/RGQjnE2DzQSwZkXthGSwYBjOYbGawMN4onkAx/myHMyTg/TLAqG9GUyB0DVelvV'
    'oGZG/QJBY2Fp2FlpOQRKeBr6pC7Lk8zZL4GJk264KoOpG8v1t7PveN+STIdTE2D548K+GDOvsv'
    'rO4ZhofS/iqN9xLucuU1HkqKUqyLvMxsWum8Zhp7zinFdBnDOgeheOHUgN/iwjupk6u1Svt+RW'
    'NJsfb2l0jrvzf0cRMbPeLZRmpDwBxBvXWo61u6uaBEVb+ooZ6K5+hx3Rld7wXktjYIZzHqUr39'
    'P5yTw28b8Y2dPFWR4vwr2/0zBxcDmTRRtQ7vPOtZPD0/LVIXkgbBiLILpycnucWt9Lq9Hc62KF'
    'iTQOAuuOxz7ObBegXjnFupiZZ9PyzO5WgT9lRpH7U7tzGLAjV+AUpjH6HA1o6bRLKOHFBPS+I9'
    'IqAYb/RpF6M/6hCmC2Rz64yYzR3y4vHKGMiAwEAAQ==",'
    '"keyMaterialType":"ASYMMETRIC_PUBLIC"'
    '},"status":"ENABLED","keyId":257081135,"outputPrefixType":"RAW"}]}')

PS512_JWK_SET = (
    '{"keys":[{"kty":"RSA",'
    '"n":"AJzlELwcDUYHiN85cyIVaODcxVQrEJ_YXdhCHJc-nFgUTBa-BF-ZVyytErUiAexED-HIh'
    '2vr6-fbDoDBTAtpIl0VFzbZffUIRsB9GI21ngwudDyhAIx9YYYT4EsNnRXFFbOI20nA68DZ9bE'
    'PK5IEjXM70DaVdTLQYUvwgtT8VRfPCWnoxts6_rp6BZcO8Z6sQVjMzazB2R8KoGtry94p0m7wP'
    '0RkI5xNg80EsGZF7YRksGAYzmGxmsDDeKJ5AMf5shzMk4P0ywKhvRlMgdA1Xpb1aBmRv0CQWNh'
    'adhZaTkESnga-qQuy5PM2S-BiZNuuCqDqRvL9bez73jfkkyHUxNg-ePCvhgzr7L6zuGYaH0v4q'
    'jfcS7nLlNR5KilKsi7zMbFrpvGYae84pxXQZwzoHoXjh1IDf4sI7qZOrtUr7fkVjSbH29pdI67'
    '839HETGz3i2UZqQ8AcQb11qOtburmgRFW_qKGeiufocd0ZXe8F5LY2CGcx6lK9_T-ck8NvG_GN'
    'nTxVkeL8K9v9MwcXA5k0UbUO7zzrWTw9Py1SF5IGwYiyC6cnJ7nFrfS6vR3OtihYk0DgLrjsc-'
    'zmwXoF45xbqYmWfT8szuVoE_ZUaR-1O7cxiwI1fgFKYx-hwNaOm0SyjhxQT0viPSKgGG_0aRej'
    'P-oQpgtkc-uMmM0d8uLxyhj",'
    '"e":"AQAB","use":"sig","alg":"PS512","key_ops":["verify"]}]}')

HS256_KEYSET = """
    {
      "primaryKeyId": 872908418,
      "key": [
        {
          "keyData": {
            "typeUrl": "type.googleapis.com/google.crypto.tink.JwtHmacKey",
            "value": "GiA2qUishZ7cDwH/j2a9xcqqusSg1jKRnPux6XRxc5rvdRAB",
            "keyMaterialType": "SYMMETRIC"
          },
          "status": "ENABLED",
          "keyId": 872908418,
          "outputPrefixType": "TINK"
        }
      ]
    }"""

KEYSET_WITH_TWO_KEYS = (
    '{"primaryKeyId":282600252,"key":['
    '{"keyData":{'
    '"typeUrl":"type.googleapis.com/google.crypto.tink.JwtEcdsaPublicKey",'
    '"value":"EAEaIBDPI66hjLHvjxmUJ2nyHIBDmdOtQ4gPsvWgYYgZ0gygIiBTEK0rTACpAb97m'
    '+mvtJKAk0'
    'q3mHjPcUZm0C4EueDW4Q==",'
    '"keyMaterialType":"ASYMMETRIC_PUBLIC"'
    '},"status":"ENABLED","keyId":282600252,"outputPrefixType":"RAW"},'
    '{"keyData":{'
    '"typeUrl":"type.googleapis.com/google.crypto.tink.JwtRsaSsaPkcs1PublicKey"'
    ',"value":"EAEagQIAkspk37lGBqXmPPq2CL5KdDeRx7xFiTadpL3jc4nXaqftCtpM6qExfrc2'
    'JLaIsnwpwfGMClfe/alIs2GrT9fpM8oDeCccvC39DzZhsSFnAELggi3hnWNKRLfSV0UJzBI+5h'
    'Z6ifUsv8W8mSHKlsVMmvOfC2P5+l72qTwN6Le3hy6CxFp5s9pw011B7J3PU65sty6GI9sehB2B'
    '/n7nfiWw9YN5++pfwyoitzoMoVKOOpj7fFq88f8ArpC7kR1SBTe20Bt1AmpZDT2Dmfmlb/Q1UF'
    'jj/F3C77NCNQ344ZcAEI42HY+uighy5GdKQRHMoTT1OzyDG90ABjggQqDGW+zXzyIDAQAB",'
    '"keyMaterialType":"ASYMMETRIC_PUBLIC"'
    '},"status":"ENABLED","keyId":482168993,"outputPrefixType":"RAW"}]}')

JWK_SET_WITH_TWO_KEYS = (
    '{"keys":[{'
    '"kty":"EC",'
    '"crv":"P-256",'
    '"x":"EM8jrqGMse-PGZQnafIcgEOZ061DiA-y9aBhiBnSDKA",'
    '"y":"UxCtK0wAqQG_e5vpr7SSgJNKt5h4z3FGZtAuBLng1uE",'
    '"use":"sig","alg":"ES256","key_ops":["verify"]},'
    '{"kty":"RSA",'
    '"n":"AJLKZN-5Rgal5jz6tgi-SnQ3kce8RYk2naS943OJ12qn7QraTOqhMX63NiS2iLJ8KcHxj'
    'ApX3v2pSLNhq0_X6TPKA3gnHLwt_Q82YbEhZwBC4IIt4Z1jSkS30ldFCcwSPuYWeon1LL_FvJk'
    'hypbFTJrznwtj-fpe9qk8Dei3t4cugsRaebPacNNdQeydz1OubLcuhiPbHoQdgf5-534lsPWDe'
    'fvqX8MqIrc6DKFSjjqY-3xavPH_AK6Qu5EdUgU3ttAbdQJqWQ09g5n5pW_0NVBY4_xdwu-zQjU'
    'N-OGXABCONh2ProoIcuRnSkERzKE09Ts8gxvdAAY4IEKgxlvs188",'
    '"e":"AQAB","use":"sig","alg":"RS256","key_ops":["verify"]}]}')

MLDSA44_KEYSET = (
    '{"primaryKeyId": 532128394,'
    '"key": [{'
    '"keyData": {'
    '"typeUrl": "type.googleapis.com/google.crypto.tink.JwtMlDsaPublicKey",'
    '"value": "EAEaoAr/BYeUMg/72y6horD5teVAl5DepPUre2yRdwptfe/X5E3pZ3N9LyggfN6S'
    'ITpvMU25ZKKahUv/2R4q/Vm28ra0z28K2Z1bzwamiyBdaFthrrDqjCQuMEpoyNJoYhDtc+u1v6'
    '9SWt3q96mhQM5H85nyUnGpRXnkGphg5vk+bHAgptwXfS9QA0ZEki6jJid76RswZZEzvoRmJIsT'
    'mKN5av6vRJrf/YxRH/v+9ec/ChG4utQvlz3Ws8Rir6Fc2cCdJGSSlfg6bDQWYqMrhWHnD0YP1A'
    'aoBK1zfW0vDLHgYDb4vMvkciCee5xtoik5NAGgfi9rCRKfCE5fDANq/PKiTzQLecvgDQCHHdIr'
    'n+xh4s6lUbGaFyNs7uND5k8x7d2rgRHPgN0cDYsUVXGV6ZBVWqUZGt6FHI5gjGoS/aBnSnOI0h'
    'DrFgDKavucZrIx4UXVdKdvurtbhauRbvGsrzG5+aSX6Zzw7KB7B/iQLdSaCVeHuItuJlebFo72'
    'ikI4xcor7eKSKC0snx8n9FLfQBc4JVUeYO9UmBmwmA5l1lJscLstU8Cvolbh/YmMnCFYH543Cn'
    '6iQsL3J7JS/KnzcW5h9PzdzuPujB+fmaZ288mbkJAiCznU4VstDc6HaMFBX/h4Xw3CVHKqyzE9'
    'HfezMTtW4bX4e6n0nxD257S7Pkaoo3mzlPcc8TNQ3Grh4j2s3Yl/hY0GOpfJoxioq7M9hiRLH8'
    'GXdpxkDvd5RkBzITpcujAlIOOZ69dROnbj91n+eqqDo6sG21XNRFhlvyoynBrsiCIJSTfs3PkM'
    'YAN7AJn7Z414o3THgCrodU2vpDLsRd804I5H6IbYnQd00yZVHXSRjltyMGQfSJN00gezE6gnMv'
    'aimcx9BhfvqS4CnoJaxQpbBU0FV7VB4JSNvLNHKRU5upnCxQB7jYTLjV5fdkidehZRnSlVOLG9'
    'ZNQBiga8D7EZSjTsM337yZI3GZYl8vdXPZLAVMcBnN+3bVwNbL8CNnzgXSijAOPYHpaVb5EzRo'
    'r4hjPmNZpXNUyqbYbjFt22kOFz1SQrptNUgMlyJbRbslYm+Co/Sts+hJEglB+MGI5mOokntZWo'
    '4rNDWlXSy5h/l/v+MGLEb65deEAEwyqrELiPhC7TyNo5opNnq7hxv1valLfZiOhTZDKWyaHAwA'
    'Mv3zHCj9s/Ceoj2Y87hUdLje+AF+/WY/hylX5jmxNzdKiACVtL3ONHsCwIoQ0OOSmeAQF0fpMz'
    'HSe6V4vpnPnngbA0bZEd7nsV1mxCKoP03+7HZEmzoXsXQkb3ZND5hj9lBYjtHV0cw06//BpRSy'
    'WgQ8JXKhhSNa7tgu38TiPtZ07y43Mgxfhabl0tfHzwBY12GPnrym3oDvqUrVLM+jrTLIACO7LR'
    'uquUjs4TeBOwNzYLys7ogbQXX4hF24W3BoXMhiXNyL5+wb8ioywC6zNHW4KM6GAa2tl5twaa18'
    'bmUUU3wgZSSoPlmQoeXAsr6px31YcLaGncnBflLmPsO5dP+SZLMX9O0hNMOu9dLVTLS7xwG5DT'
    'WqlIf2aY10e0vABZTrKUvA3pOD1dZzU88te4mvu9pT62bBdKmDVG7J/xyh96G1CLA70qt7WTGc'
    'zOcb9Kj/XU/XK1/+wGjSyPHgftj9KhVBSR8b1jPEEGV96ZTIrD0wjepL1EqLgi/+kvalDYn1Pd'
    'k2+SlN7uo0cJMBxql7Vcv7uPuBf9gHfpNpucTQFRowYc6WZOmdlA1eLjnmzisY7C",'
    '"keyMaterialType": "ASYMMETRIC_PUBLIC"},'
    '"status": "ENABLED",'
    '"keyId": 532128394,'
    '"outputPrefixType": "RAW"}]}'
)

MLDSA44_JWK_SET = (
    '{"keys":[{"kty":"AKP",'
    '"pub":"_wWHlDIP-9suoaKw-bXlQJeQ3qT1K3tskXcKbX3v1-RN6WdzfS8oIHzekiE6bzFNuWS'
    'imoVL_9keKv1ZtvK2tM9vCtmdW88GposgXWhbYa6w6owkLjBKaMjSaGIQ7XPrtb-vUlrd6vepo'
    'UDOR_OZ8lJxqUV55BqYYOb5PmxwIKbcF30vUANGRJIuoyYne-kbMGWRM76EZiSLE5ijeWr-r0S'
    'a3_2MUR_7_vXnPwoRuLrUL5c91rPEYq-hXNnAnSRkkpX4Omw0FmKjK4Vh5w9GD9QGqAStc31tL'
    'wyx4GA2-LzL5HIgnnucbaIpOTQBoH4vawkSnwhOXwwDavzyok80C3nL4A0Ahx3SK5_sYeLOpVG'
    'xmhcjbO7jQ-ZPMe3dq4ERz4DdHA2LFFVxlemQVVqlGRrehRyOYIxqEv2gZ0pziNIQ6xYAymr7n'
    'GayMeFF1XSnb7q7W4WrkW7xrK8xufmkl-mc8Oygewf4kC3UmglXh7iLbiZXmxaO9opCOMXKK-3'
    'ikigtLJ8fJ_RS30AXOCVVHmDvVJgZsJgOZdZSbHC7LVPAr6JW4f2JjJwhWB-eNwp-okLC9yeyU'
    'vyp83FuYfT83c7j7owfn5mmdvPJm5CQIgs51OFbLQ3Oh2jBQV_4eF8NwlRyqssxPR33szE7VuG'
    '1-Hup9J8Q9ue0uz5GqKN5s5T3HPEzUNxq4eI9rN2Jf4WNBjqXyaMYqKuzPYYkSx_Bl3acZA73e'
    'UZAcyE6XLowJSDjmevXUTp24_dZ_nqqg6OrBttVzURYZb8qMpwa7IgiCUk37Nz5DGADewCZ-2e'
    'NeKN0x4Aq6HVNr6Qy7EXfNOCOR-iG2J0HdNMmVR10kY5bcjBkH0iTdNIHsxOoJzL2opnMfQYX7'
    '6kuAp6CWsUKWwVNBVe1QeCUjbyzRykVObqZwsUAe42Ey41eX3ZInXoWUZ0pVTixvWTUAYoGvA-'
    'xGUo07DN9-8mSNxmWJfL3Vz2SwFTHAZzft21cDWy_AjZ84F0oowDj2B6WlW-RM0aK-IYz5jWaV'
    'zVMqm2G4xbdtpDhc9UkK6bTVIDJciW0W7JWJvgqP0rbPoSRIJQfjBiOZjqJJ7WVqOKzQ1pV0su'
    'Yf5f7_jBixG-uXXhABMMqqxC4j4Qu08jaOaKTZ6u4cb9b2pS32YjoU2QylsmhwMADL98xwo_bP'
    'wnqI9mPO4VHS43vgBfv1mP4cpV-Y5sTc3SogAlbS9zjR7AsCKENDjkpngEBdH6TMx0nuleL6Zz'
    '554GwNG2RHe57FdZsQiqD9N_ux2RJs6F7F0JG92TQ-YY_ZQWI7R1dHMNOv_waUUsloEPCVyoYU'
    'jWu7YLt_E4j7WdO8uNzIMX4Wm5dLXx88AWNdhj568pt6A76lK1SzPo60yyAAjuy0bqrlI7OE3g'
    'TsDc2C8rO6IG0F1-IRduFtwaFzIYlzci-fsG_IqMsAuszR1uCjOhgGtrZebcGmtfG5lFFN8IGU'
    'kqD5ZkKHlwLK-qcd9WHC2hp3JwX5S5j7DuXT_kmSzF_TtITTDrvXS1Uy0u8cBuQ01qpSH9mmNd'
    'HtLwAWU6ylLwN6Tg9XWc1PPLXuJr7vaU-tmwXSpg1Ruyf8cofehtQiwO9Kre1kxnMznG_So_11'
    'P1ytf_sBo0sjx4H7Y_SoVQUkfG9YzxBBlfemUyKw9MI3qS9RKi4Iv_pL2pQ2J9T3ZNvkpTe7qN'
    'HCTAcape1XL-7j7gX_YB36TabnE0BUaMGHOlmTpnZQNXi455s4rGOwg",'
    '"use":"sig","alg":"ML-DSA-44","key_ops":["verify"]}]}'
)

MLDSA44_KEYSET_TINK = (
    '{"primaryKeyId": 826043523,'
    '"key": [{'
    '"keyData": {'
    '"typeUrl": "type.googleapis.com/google.crypto.tink.JwtMlDsaPublicKey",'
    '"value": "EAEaoApKg7ach4s2fPhYGmbVDHDEWXUV2Q1XtPfHuIQsjDTwytz1thykfYCy8pyg'
    'YvZPjw8px8kcRF1m3e/6jxQUQBwaIqN7DQPpfY5ra8fORSQOLHB2VeFJ9I8y20NV6QwwtYNc0L'
    '79e+GYM7zXUjX1d+KCY72jzfpYj60hhFBwNnLdt0rAE1DtzLjRwKJl74B24uRZlnywzlmsy1Sd'
    '+oHSyEQcjGZ7PhWKPL3TTDpQ4E+GbGkrsCYX7pzJHhNjCFXC6VFieWEwbG4f5TTVy2YbETeeJs'
    '27eeWS1c+JEOthY0yjfl46RwbOgmgNi39qe82hfzpTNpwOR03O4fl77v0UP2N4/Wi2PM1v8LCk'
    'OvP3KDrz9P2/N2opTw6u/5rH5eQ6eLuNjEd6dnnPT0AQjVJzv0H92YwFiU4rFVZoj7AB4ZOlEV'
    '360hsKoGgbYaWOzxsaHAHTIogB87uGszqvUDV2VwcWqSJ9z1qHonDRK0XwNXiQeZ0gzIn4GCST'
    'QZgQwlND1FxEY2avT0AcF/vao5KQhi6tGApdivuiVSsiNBQlf3B/n6rzRIN4X6GwZMB4dDICQe'
    '5cvllQTMTgssKMda2oVckW7wCmpDibn1m00gARewJnoa7R1FkJbxRSvNAUU3THD+1QYjdTKT0C'
    'bELMDavb6Bww92MQNDZ+ffUuoKfRK974oWJYzICFtwn5lA2jHwBK7oXJ20VxMSNLxzbhWCvlqz'
    'rKxOB26aHzGdCTqEQl2E4Jpvd1PI7MlNYP0C8vla/dyZEQjGGxJnCyS4wkTyXC2vArVljmEpfe'
    'QI2s7HGs63cy0wYORa8sCVZk8URLP0HfJf5WAoGuYJmjnRKNZBfIlXlJMrUmthRZmu04cOUEO2'
    'cclAZ6fRcoKf5mQFlTrHbH5HmSkobILJ17TQZ0DoV7IggG0QHgYE53dRusqLVC1E7Qc+rbFeNO'
    'qBRfp2ZaqGYofh0KeYHM55XAv1+XE7acZv0rhKk50sHAihnOHeRD1P7N8j+5UraCvXZTtN1Gm2'
    'Zfz0fEyBfz7/NjlM/g4r7s8wE2Jkv14LFgvR2ySA2V6g46vBNX1rBZ59agKvs89vusjcrAvnAE'
    'ibDBiycrDX1KP0mWUWWlz+Pm6fzPHlo+CX3Gu4DNvdCCQr+jmdosraTerChF2bgrFcybcchwyv'
    'fNR/+h9D9d6UvMVjnFOQ0LxvSDCZlzAdZZZc4y1cJHvLPKhLDvHqM9EF/Vq5fZZ1dIMj0tVNN3'
    'bMkIpb914ZDcUwhZIRm9PBF0akvfBK6WbRoJr8+DAjcsW3DDKnvzKGQZCuS4pGELBnBgzrkJp+'
    'Gn2st6EfDE/lpqI0V2LAuFnLmUOzaY+iAjpjX6RfpwA2VUBLnhbgTa3EfohnLIvlkt0+w2hJSG'
    'bCGPh3abIFOZYUK2tPa4VCLmUdEcPBHWniD3HQARDAFKIBY7j/RoPBwxEw5s8FZRkITWzFpfUh'
    'TOhIru3asYP3fHjPwIz0D0ae5c0nYp8HiNft7m8TZu/GIJklZCnHU+0FWH5henar9rtFI19UAV'
    'SmLWN6PNjfL7FLggohQpumYvsLDB0xs1LWhREMaSF63n7W2SmAv6rAxULVRZXUBoGve3hAAFPa'
    'xJCfNki7b98hfOhHMT0AB3hMUeY/QN4IyUmO1JAXZaJIL8w5iBiXZMvhuxxWW9BWLN7fZXP5Tf'
    'PWW08eEOwovpdwAKTIEUfFdhB6qiuxA1T6hYMBPQvA5OD0+Yl2jTbQxCOrNccCbj",'
    '"keyMaterialType": "ASYMMETRIC_PUBLIC"},'
    '"status": "ENABLED",'
    '"keyId": 826043523,'
    '"outputPrefixType": "TINK"}]}'
)

MLDSA44_JWK_SET_KID = (
    '{"keys":[{"kty":"AKP",'
    '"pub":"SoO2nIeLNnz4WBpm1QxwxFl1FdkNV7T3x7iELIw08Mrc9bYcpH2AsvKcoGL2T48PKcf'
    'JHERdZt3v-o8UFEAcGiKjew0D6X2Oa2vHzkUkDixwdlXhSfSPMttDVekMMLWDXNC-_XvhmDO81'
    '1I19XfigmO9o836WI-tIYRQcDZy3bdKwBNQ7cy40cCiZe-AduLkWZZ8sM5ZrMtUnfqB0shEHIx'
    'mez4Vijy900w6UOBPhmxpK7AmF-6cyR4TYwhVwulRYnlhMGxuH-U01ctmGxE3nibNu3nlktXPi'
    'RDrYWNMo35eOkcGzoJoDYt_anvNoX86UzacDkdNzuH5e-79FD9jeP1otjzNb_CwpDrz9yg68_T'
    '9vzdqKU8Orv-ax-XkOni7jYxHenZ5z09AEI1Sc79B_dmMBYlOKxVWaI-wAeGTpRFd-tIbCqBoG'
    '2Gljs8bGhwB0yKIAfO7hrM6r1A1dlcHFqkifc9ah6Jw0StF8DV4kHmdIMyJ-Bgkk0GYEMJTQ9R'
    'cRGNmr09AHBf72qOSkIYurRgKXYr7olUrIjQUJX9wf5-q80SDeF-hsGTAeHQyAkHuXL5ZUEzE4'
    'LLCjHWtqFXJFu8ApqQ4m59ZtNIAEXsCZ6Gu0dRZCW8UUrzQFFN0xw_tUGI3Uyk9AmxCzA2r2-g'
    'cMPdjEDQ2fn31LqCn0Sve-KFiWMyAhbcJ-ZQNox8ASu6FydtFcTEjS8c24Vgr5as6ysTgdumh8'
    'xnQk6hEJdhOCab3dTyOzJTWD9AvL5Wv3cmREIxhsSZwskuMJE8lwtrwK1ZY5hKX3kCNrOxxrOt'
    '3MtMGDkWvLAlWZPFESz9B3yX-VgKBrmCZo50SjWQXyJV5STK1JrYUWZrtOHDlBDtnHJQGen0XK'
    'Cn-ZkBZU6x2x-R5kpKGyCyde00GdA6FeyIIBtEB4GBOd3UbrKi1QtRO0HPq2xXjTqgUX6dmWqh'
    'mKH4dCnmBzOeVwL9flxO2nGb9K4SpOdLBwIoZzh3kQ9T-zfI_uVK2gr12U7TdRptmX89HxMgX8'
    '-_zY5TP4OK-7PMBNiZL9eCxYL0dskgNleoOOrwTV9awWefWoCr7PPb7rI3KwL5wBImwwYsnKw1'
    '9Sj9JllFlpc_j5un8zx5aPgl9xruAzb3QgkK_o5naLK2k3qwoRdm4KxXMm3HIcMr3zUf_ofQ_X'
    'elLzFY5xTkNC8b0gwmZcwHWWWXOMtXCR7yzyoSw7x6jPRBf1auX2WdXSDI9LVTTd2zJCKW_deG'
    'Q3FMIWSEZvTwRdGpL3wSulm0aCa_PgwI3LFtwwyp78yhkGQrkuKRhCwZwYM65Cafhp9rLehHwx'
    'P5aaiNFdiwLhZy5lDs2mPogI6Y1-kX6cANlVAS54W4E2txH6IZyyL5ZLdPsNoSUhmwhj4d2myB'
    'TmWFCtrT2uFQi5lHRHDwR1p4g9x0AEQwBSiAWO4_0aDwcMRMObPBWUZCE1sxaX1IUzoSK7t2rG'
    'D93x4z8CM9A9GnuXNJ2KfB4jX7e5vE2bvxiCZJWQpx1PtBVh-YXp2q_a7RSNfVAFUpi1jejzY3'
    'y-xS4IKIUKbpmL7CwwdMbNS1oURDGkhet5-1tkpgL-qwMVC1UWV1AaBr3t4QABT2sSQnzZIu2_'
    'fIXzoRzE9AAd4TFHmP0DeCMlJjtSQF2WiSC_MOYgYl2TL4bscVlvQVize32Vz-U3z1ltPHhDsK'
    'L6XcACkyBFHxXYQeqorsQNU-oWDAT0LwOTg9PmJdo020MQjqzXHAm4w",'
    '"use":"sig","alg":"ML-DSA-44","key_ops":["verify"],"kid":"MTxsgw"}]}'
)

MLDSA65_KEYSET = (
    '{"primaryKeyId": 977229134,'
    '"key": [{'
    '"keyData": {'
    '"typeUrl": "type.googleapis.com/google.crypto.tink.JwtMlDsaPublicKey",'
    '"value": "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'
    'Qw5MJhTszn8d2RBOH9InsM99z0/0XA==",'
    '"keyMaterialType": "ASYMMETRIC_PUBLIC"},'
    '"status": "ENABLED",'
    '"keyId": 977229134,'
    '"outputPrefixType": "RAW"}]}'
)

MLDSA65_JWK_SET = (
    '{"keys":[{"kty":"AKP",'
    '"pub":"XP4g5oYJXqH50toqRqxHx-0oXPnNti8nXk5LwvCGQ6bd5uOx2nrkFLV2o_ATN5LcWfX'
    'UA0gLyGm3xH-fk_f82Tjh-UaE-bRJsfBBqMyKpzFKTjUUWxK4RRLXkblggsWZ6jGRYhR2uvzSj'
    '9_hUJPLg2dgtDk1HIMKaUVPRQf33wyutSd3VFyInk2M4aGjSf_FcAcQ9M2Kl5TgyDp7vbmcLda'
    '27byZhgsyZkZTbA8MUbTzIhyHWpPc_sZwFtONVCFKxIXtipZJIlOUpEIeK2mkAjV9vWoB8eFff'
    'ZTShHr4oOfXx5GVzbgofVAOm-jRmOIjravNk9b9FB92t8KkF-MdrIcB_M1Nvw66f7mspl_1EdH'
    '6ty_657r_yci7F3gdSh2FvOSopLrwdq0Dj1RMKF-6XpW8buXHTC9hzsMKE6nLjvUIUpyFiQmiE'
    'oztr3ForADHeSfPRalmGxA4r_SmdMlHffKlpzZ7rHJLQOkGdaLCXEjOYXSCrIC1Ediaaphekqr'
    'hucw5hV43PrGC8UVLSdOzXi-07pp0OVeRuafZC6zWZ6_i8NB5kIDxCMZifMvaYaoVg-9iwfzsp'
    'urfU1cTuPgcRlX1ykLsxcIiCvwQL1r_ge50aYXlbyKjlCbNclIk1YIrQstIRLaHV-RijxSq7Cw'
    '8HU-k3bQHvPcs5t3CLVqM7fWZ8Bs3VF7BeMsfcDKxA11mnEKhxep5KWG901CdsuYQp0JFfdZC-'
    '97FQbKZR16a_M0gBn-K9j8zVuGv0eh8fEcqChOep0jlbEwn-bbKbULTX55oSff-xvBE26MVnh7'
    'xO3aw_afnfgARvKd3cAkqeDamp62xQvIPzHU6xmaGKVohSGeeJfvRbM-Kov-Khnywjtgsck-TJ'
    '_K4deqHET01t-HbKTYeCpV3WJVI9YjEu07GA0Y-oFX-N6u5wI5juSCvKMcX3C8U8B_HSIRVYHc'
    'foItpVs5CzaaisqyEbEdK8RLwQZHksHKsFByCwdLL_nb2CYZgudH-UZqzrkIOEwl4nvPQNmpAY'
    'c2kABdJT4v-JL9bvqzjUtPfR_HNCrFKv7zYqKmoFR49wJ8_a_si2xvUpvpRgIqWNsCqaLr8P5R'
    'OdmgjGJ5D7x5g9yTCDhCNSoSBgqOh2pFStsYIUa_dJE8RRwVuSLspDtVJhUaG97veRHgnnhyQt'
    'G-3HG_07oEvsE4DmDcxxv4AzKUfn_Pnx7iQFpebuqgXFPDn6h_SM2VDABxk3SijsWMK45V_MCM'
    'aKEf8dF4te-ydRygyZ7lEyd2vwSRhnGG_3pyX90LjdiZES5JhaXoe4uTSXvnd2ubLlLCZg3a5b'
    'W4xTQM7UT0e_ptvZwSlz2_uRHMIYQiqihmwAjBzsDvmRdeErvexwgxAOcVlsaa_Xa2IgWfrBHb'
    'hAvj6-IBE-IFaybY86PFAvu-jDHmLQguIrVKQLtppsnyC97eHfgm7ynzar1H30TgMTNPnGmmuM'
    'xBmcl7USSIIc5LemV06NLBCNi0gQW5XL9Yp0zZPePzQdPQ4CQJVMfmNfQc_xeEauqkZJou1Wcf'
    'bwVZnnqsWjGxC2nuhdJyASS6maePBii0hCvaGQqs_HfLUenSnsPITDxmNHl_ITA_yY7Hgc4HqH'
    '2ZSx1FUTny6KciP7LzRW_Yc57LnOPqRUgqOVMooFGPRn9qwzLzG4Nz83_acvzgz_03H5HtflUW'
    'f9ObdWwL74qS82IGCs32IT65-QlNiu5Nuh1APmXAk-0jttF6lX-Vf3XbSaDldRyt7J6mP-rscf'
    'XiXMwJNAfZBhV1mlafYGaBsUoCCw5feUMHDBcW5E5R8-3JfvoSBJd02H8x0mhNiOeXtfWSAKUL'
    'FghZnPsBoQ66SKxqPct-ZmJraQidhKsJu47i-b3-lLxA536MxgjYDmWmXjnHRvYLPPKt5x_iWf'
    'CNx3P0GYpdeLq-EgwIoSKoevKXzGqmPPm8ubQWxn-V5uhW9VkJFoBzNDBz3nbVsKP_A_39VS8V'
    '39BweaDpCUHDznNOdeHQP-qZUA5sGP_XQbAP5yO7XnvI6Z9rIFr8mIKdg6RmJhZZQlYoMth5Uj'
    'E6fqRxyZdcQelhgxvEhq2vXltSB9vPe4Urhqigr6x0qbz7D2FlqFmn2VE7mVA0UZLDjIZHTCAp'
    'io_Dpm7i6yD7Pw71B0BxI3UKm6elorGYh3MtUQP-6GuGy1KyiBa0AyKaQZ3HS-qbSl7ZU3Ut3E'
    'tHc58d1L98hLdrPVt2C8MIiGXp2BSLS1oCyWaWVHyKFCYllCn9c5a7C3fWqBRBqAE8MglLxVGk'
    'xbjhdKCkePBTiSEIoqyjJdAmYuAalGqXoiCiyf51oE4dZMRkN45H_INojRorO3Wp2WJmf8JQzf'
    'hZyMveIq4d6S1eRd0tJ6XGurcl4adqi5k9gRUv4UbNBXwKf2YW5spa-x_Z4VCEClTx_pao8GwH'
    'OZ08jyn_eASxDEZQsZXmtxO0XAzfPdvw1vlWGDN9Z5Kn2PF_2outnDXawEEEZ2WR2DlQXvUwAS'
    'Y7_IM9aTyyQ5El3BbzZFAPSoFeRGY3LHm4nduCVTpRRh32u7TkdBbceVqKRMwgjNkMOTCYU7M5'
    '_HdkQTh_SJ7DPfc9P9Fw",'
    '"use":"sig","alg":"ML-DSA-65","key_ops":["verify"]}]}'
)

MLDSA87_KEYSET = (
    '{"primaryKeyId": 1983981627,'
    '"key": [{'
    '"keyData": {'
    '"typeUrl": "type.googleapis.com/google.crypto.tink.JwtMlDsaPublicKey",'
    '"value": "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",'
    '"keyMaterialType": "ASYMMETRIC_PUBLIC"},'
    '"status": "ENABLED",'
    '"keyId": 1983981627,'
    '"outputPrefixType": "RAW"}]}'
)

MLDSA87_JWK_SET = (
    '{"keys":[{"kty":"AKP",'
    '"pub":"M-OAmZl9YTVcZRclOyqwS88VXgG_WYNoT9EwzUC4qAN1V-paioLPdiDPd_3AWQhgeo9'
    '3opOWhjFP7YJ2UnWiptcqMtMuh3ix3wMx0k7wsSmHHvj6vIkUW1Exww5tGYpFJ8dtCBPVn9MtG'
    'GvQUEwFGlomfBL49mSpaNSShkKwFQcyGyUyCwo_414FLuOoSwDqHzoMvBGI-SF72O3upXTsmSS'
    'its0BBvIAb3g8COgX_LLXY9ySI-oQ0BElzIplkffWOLzEJVe7xYrFwSwj1hnZaoeA3cRe88iGm'
    'BxL78yWJSjlF_1Oo-Fok-J9vZOnjm8XIZFnO1Fz2Jr5MNCLXkvexw11dDH9R57M90CdaofZLFl'
    'VXZLndRS9A1VKujCvohbPo909JDEhfQMqQXEmS0_zkotP0l25ie6fVibZfv1fK8D7FpDy1Cfbz'
    'DTn0Y1YaWu394p6DxrmiCpuFlAx09Wbw2pbXR93HUiiti2OHXXcnVCjsnxPK5n6cIw70exwIbc'
    '_z2R3GSVQnk1dEn63v83Km-hqYLWiqXCT3NE3RAZyeDvdgb8hBpqLa4CrY-mgHiFqVppomiGxi'
    'bEFryRMgSRqfLSWOXKDB-nR_sIIxi_MnypsXt1KlaF9U1EoH5iOuFH2O9kYZV0YU2qCrPBJLW5'
    'JyTUyHBch81JcvlfSfWLarw09EzXkDLJJRKTFa9Ws2bUJVQAcThgH07gf-ZAZeamPzYfDnBiBg'
    'ANoWfGD1vLHZbD6s5ocKno7phaGI0KT7UxejK1Or8fz0W7pU-1HUW4QW5g-ebc-VDbrRngX8r0'
    'JlgbdSo2pLRIN2KYcsh8OsupJgDdEyize9P787HktpE0EHng3UghvKFAEm1SbNN3gStng8Nh6B'
    '1jaPHjnJjtDFk1uRZPM3kMX5J5ryhqoWwvDphjdaVW-6zJjOFt8rSxnGqxsWAQxV-OH92cyxgC'
    '3_0IC3IsFZZN3lowPD4fElOJ2yvONA0mIdW9j3PX6J6y2u8nwWFIAT2vahf0e4i3LZHLKdWbg7'
    'cs3_t_l_-B4oG2ud-M1Wl6bbz6tl-EGdrvQXfodBPvH60T9wE1J58OlqDDVf9JWYHsD8PBcoav'
    'cuJhl3zuzBBLOGSQVigUMoJMUn4CKH59C1ackPQ13qV9DsvRgspyxvD8_xtK9I3I8ZWqODIIgU'
    'bcVesV61XibgsOnHU_97hzqxQ07qWo547VYn42_4jLrmy3EklDD8ZB1-sq2oOK03NtS6ZvCkOP'
    'NiJi96EaqlfcAiVrFQvVbRIb72vXw8I1QalZR4fZh506uxjeJXh9QW0zuATSfJxRvrt6Gu9-jc'
    'vmpzkg2amWsnQYI50K8ftd89COZQ7dIINHGY8KhPSQnWxcvXya8wQp9ICwbghKQtnA-0ySULTh'
    'gESC-DnpwVx-TpwFHyh9kFlh7k-v1puSiggGxNqQgtRYkjKRzNp-JXA6l8bA6quPFdYTeNkrE8'
    '-oso-CgG2mgYml_Y3cgK7Qp2mN7YbnysnfICGbyCiUvu9DfMzPP6hGtu2RKlTL0EIXLFZTpa1o'
    'R40saC02kRS-n2D0Rjgu18A9A_KyaOohQAMZyoAnMocMt4_o93r2csPbRSszWhCb6UGfr9ydib'
    'sWi9HN9Z73d6SzlnMSDKQqt6Kikw5kOwmFO_C8nJ5xY0PZ44YknMtuvAXBbaQmjXdKsSahJy-8'
    'JNhX9n6urRB4ydYeMujURRlfPKo_qQyNLLdiiVQFCKlur3I0mwACZ31OfaN9ZA65vVOKmoIhV6'
    'RNYN_LguApokiNPQAB_8Z67BxHht9evFGKI9_Ghyxw_E6lQtUdFe0hNneDk6G__eefer41rrjv'
    'lX35kmP6ugzFE_6uHTsygnbiX2jREWlXAuXDQvW7DTP9zFMwIUEGQGSVYUVksKAIfm4upTg9o_'
    'tXvaJn4KhhZkBcdHQNdiedGA5rIeaEvs0hfuS6MFplMiQLpN678aSVZH-q4Zo57xsID0h_hRvd'
    'NnLdqS0Mx3-Khh2QVrUplTJaTwaWSNB77ssVlUiVv9zTJK7x00X4nSPqa92FuyrjCTc2jwQbN8'
    'WW_raRbAllDEvQNYnqL4BzhsxCcVazJLh86O4PZfZ1xrAXr8ZxRmuOAzs276pKyXSD17_vbpQo'
    'kIo9WsGFDttOcPEZX2rkFksSFx_Kxn1h08ha1EVIjkSZ7jDAy8uHIlevGV9wWwtblH44VXVLas'
    'fQlhhwP-_1shWFrnR3Shy_BTS78DTNbfpfOrtOkaIH32m0Om1T3MeOGgZ-tDIlr51_8VIDWFUu'
    'rhoCWROla2mTYeeqSmHQbnMaz0Fj63vwkZ_sw5xCMBogtq3iKWIrbs_oaUcHQ6qcSMAbI-cx9c'
    'cSm-TUomsg7Gf82BynZbwW7r31OwIr4uqyiHobLBWB6asWn2b7eC6oA-eOitJ7w-LreLVIvs6o'
    'jNq_lxaTfXZJ_7kplyih-V1pFBQmUSg063xk8wRJpwQkgPuxsj9lr_gvKEAB9RnrQMtd1Im59W'
    'u2ijAHyZ0QW44tX34KZzphNL-rDZZURFtW8VxjeMCN8MHIrdw9kkSsav5A_B8C096roISvGztv'
    'Lx-AAZX491LvnmHs9lFDXaur8d80vKof82iqkgeucZVRKadspufQJCDpvl_fnU4krVwBOTbxbC'
    'T5P-4wdult6Kal9ozY6-sM1eSV9PvxROGtWua_S5kqvecAs7gqfh5v6PajehaSUVQ4aHEb9Q9Z'
    'jjOzhwtr64NieEkwscg0ZB9mQL2XlJFYQ8vxHViLw_JSTH-8OBASIwDsAVU8hbGAqaLL6xGj08'
    'glu5fB66yEYYh1xPP8L_OpBZ3DwlUpNRwUx5cHQh7MoFjDVFrbzcuuFfgmPkP0q9yCbrCPaJC8'
    'kLK_Tc1FVRVdLvOrQElv5n04ZCd481N4KfnhKZGtjUE8hVTldOjnf277E7Ij0Gx_PaqvZI1QVg'
    'DLZ0PXokGahefT1pn5SQ1YWcpHxwDnCZMH2I0h7hRQ3JrQVzBGJE8EU-rvJrUzpp5tjcHjY6q3'
    'TRqrMxndeUQ7nD6P1yQ3kYV6qgz9IEEdpl0qG6FfUfayqZ9IAYqyl8OlPPW083SK0aOwj7oiyx'
    'Zs_iSTVxwgfB47_QgHXxak-qHez8lyQ913SSdI62rjET5ZgmDAilZKxnSRGKHqnMsBnMSGtKIM'
    'pFQf9wf2QKmS-RfjZRGZ4jp5SY4cfUekbOIW3Rm7J-leVyAL_qoB5nxCf_aeIb_3VG-mFAxHW6'
    'Ckg_GEJMRGesZgcDwbGYUQOnFI9DVDn_UMeZiHJ-mTiXqFmDBEm3u3zTy6_LpR_5CFLKyk5PAE'
    'Jy23X2W_Uv3Tr7hd4efciRn9zYn_twtFQGcypjxwKL6kVpKg0Dw9h0Ya5gKVvTWjMg1nshzHQQ'
    'unuU_42bZoQz9C7mCGcuatWg-B1b_Ojey9ZE-LRR5HQjfQOy9XYCq34k9r6",'
    '"use":"sig","alg":"ML-DSA-87","key_ops":["verify"]}]}'
)


class JwkSetConverterTest(parameterized.TestCase):

  @parameterized.named_parameters([
      ('ES256_RAW', ES256_KEYSET, ES256_JWK_SET),
      ('ES384_RAW', ES384_KEYSET, ES384_JWK_SET),
      ('ES512_RAW', ES512_KEYSET, ES512_JWK_SET),
      ('WITH_DISABLED_KEY', KEYSET_WITH_DISABLED_KEY, ES256_JWK_SET),
      ('ES256_TINK', ES256_KEYSET_TINK, ES256_JWK_SET_KID),
      ('RS256_RAW', RS256_KEYSET, RS256_JWK_SET),
      ('RS384_RAW', RS384_KEYSET, RS384_JWK_SET),
      ('RS512_RAW', RS512_KEYSET, RS512_JWK_SET),
      ('RS256_TINK', RS256_KEYSET_TINK, RS256_JWK_SET_KID),
      ('PS256_RAW', PS256_KEYSET, PS256_JWK_SET),
      ('PS384_RAW', PS384_KEYSET, PS384_JWK_SET),
      ('PS512_RAW', PS512_KEYSET, PS512_JWK_SET),
      ('PS256_TINK', PS256_KEYSET_TINK, PS256_JWK_SET_KID),
      ('TWO_KEYS', KEYSET_WITH_TWO_KEYS, JWK_SET_WITH_TWO_KEYS),
      ('MLDSA44_RAW', MLDSA44_KEYSET, MLDSA44_JWK_SET),
      ('MLDSA44_TINK', MLDSA44_KEYSET_TINK, MLDSA44_JWK_SET_KID),
      ('MLDSA65_RAW', MLDSA65_KEYSET, MLDSA65_JWK_SET),
      ('MLDSA87_RAW', MLDSA87_KEYSET, MLDSA87_JWK_SET),
  ])
  def test_convert_from_jwt_key(self, tink_keyset, expected_jwk_set):
    keyset_handle = tink.json_proto_keyset_format.parse_without_secret(
        tink_keyset
    )
    jwk_set = jwt.jwk_set_from_public_keyset_handle(keyset_handle)
    self.assertEqual(jwk_set, expected_jwk_set)

  @parameterized.named_parameters([
      ('ES256_RAW', ES256_JWK_SET),
      ('ES384_RAW', ES384_JWK_SET),
      ('ES512_RAW', ES512_JWK_SET),
      ('ES256_TINK', ES256_JWK_SET_KID),
      ('RS256_RAW', RS256_JWK_SET),
      ('RS384_RAW', RS384_JWK_SET),
      ('RS512_RAW', RS512_JWK_SET),
      ('RS256_TINK', RS256_JWK_SET_KID),
      ('PS256_RAW', RS256_JWK_SET),
      ('PS384_RAW', RS384_JWK_SET),
      ('PS512_RAW', RS512_JWK_SET),
      ('PS256_TINK', RS256_JWK_SET_KID),
      ('MLDSA44_RAW', MLDSA44_JWK_SET),
      ('MLDSA44_TINK', MLDSA44_JWK_SET_KID),
      ('MLDSA65_RAW', MLDSA65_JWK_SET),
      ('MLDSA87_RAW', MLDSA87_JWK_SET),
  ])
  def test_convert_jwk_set_to_public_keyset_handle_and_back(self, jwk_set):
    keyset_handle = jwt.jwk_set_to_public_keyset_handle(jwk_set)
    output_jwk_set = jwt.jwk_set_from_public_keyset_handle(keyset_handle)
    self.assertEqual(output_jwk_set, jwk_set)
    # check that all keys are raw.
    for key in keyset_handle._keyset.key:
      self.assertEqual(key.output_prefix_type, tink_pb2.RAW)

    # test deprecated to/from keyset_handle functions.
    self.assertEqual(
        jwt.jwk_set_from_keyset_handle(jwt.jwk_set_to_keyset_handle(jwk_set)),
        jwk_set)

  def test_es_conserves_empty_kid(self):
    jwk_set_with_empty_kid = ES256_JWK_SET_KID.replace('"ENgjPA"', '""')
    keyset_handle = jwt.jwk_set_to_public_keyset_handle(jwk_set_with_empty_kid)
    output_jwk_set = jwt.jwk_set_from_public_keyset_handle(keyset_handle)
    self.assertEqual(output_jwk_set, jwk_set_with_empty_kid)

  def test_primary_key_id_missing_success(self):
    keyset = ES256_KEYSET.replace('"primaryKeyId":282600252,', '')
    keyset_handle = tink.json_proto_keyset_format.parse_without_secret(keyset)
    jwk_set = jwt.jwk_set_from_public_keyset_handle(keyset_handle)
    self.assertEqual(jwk_set, ES256_JWK_SET)

  @parameterized.named_parameters([
      ('ES256_RAW', ES256_KEYSET),
      ('RS256_RAW', RS256_KEYSET),
      ('PS256_RAW', PS256_KEYSET)
  ])
  def test_from_legacy_ecdsa_keyset_fails(self, keyset):
    legacy_keyset = keyset.replace('RAW', 'LEGACY')
    keyset_handle = tink.json_proto_keyset_format.parse_without_secret(
        legacy_keyset
    )
    with self.assertRaises(tink.TinkError):
      jwt.jwk_set_from_public_keyset_handle(keyset_handle)

  @parameterized.named_parameters([
      ('ES256_RAW', ES256_KEYSET),
      ('RS256_RAW', RS256_KEYSET),
      ('PS256_RAW', RS256_KEYSET)
  ])
  def test_from_crunchy_ecdsa_keyset_fails(self, keyset):
    crunchy_keyset = keyset.replace('RAW', 'CRUNCHY')
    keyset_handle = tink.json_proto_keyset_format.parse_without_secret(
        crunchy_keyset
    )
    with self.assertRaises(tink.TinkError):
      jwt.jwk_set_from_public_keyset_handle(keyset_handle)

  def test_from_hs256_keyset_fails(self):
    keyset_handle = tink.json_proto_keyset_format.parse(
        HS256_KEYSET, secret_key_access.TOKEN
    )
    with self.assertRaises(tink.TinkError):
      jwt.jwk_set_from_public_keyset_handle(keyset_handle)

  def test_from_private_keyset_fails(self):
    keyset_handle = tink.json_proto_keyset_format.parse(
        PRIVATEKEY_KEYSET, secret_key_access.TOKEN
    )
    with self.assertRaises(tink.TinkError):
      jwt.jwk_set_from_public_keyset_handle(keyset_handle)

  def test_ecdsa_without_use_or_key_ops_to_public_keyset_handle_success(self):
    jwk_set = """{"keys":[
        {
           "kty":"EC",
           "crv":"P-256",
           "x":"KUPydf4k4cS5EGS82npjEUxKIiBfUGP3wlN49A2GxTY",
           "y":"b22m_Y4sT-jUJSxBVqjrW_DxWyBLopxYHTuFVfx70ZI",
           "alg":"ES256"
        }]}"""
    # ignore returned value, we only test that it worked.
    jwt.jwk_set_to_public_keyset_handle(jwk_set)

  def test_ecdsa_private_key_to_public_keyset_handle_fails(self):
    # Example from https://datatracker.ietf.org/doc/html/rfc7517#appendix-A.2
    jwk_set = """{"keys":[
        {
           "kty":"EC",
           "crv":"P-256",
           "x":"MKBCTNIcKUSDii11ySs3526iDZ8AiTo7Tu6KPAqv7D4",
           "y":"4Etl6SRW2YiLUrN5vfvVHuhp7x8PxltmWWlbbM4IFyM",
           "d":"870MB6gfuTJ4HtUnUvYMyJpr5eUZNP4Bk43bVdj3eAE",
           "alg":"ES256"
        }]}"""
    with self.assertRaises(tink.TinkError):
      jwt.jwk_set_to_public_keyset_handle(jwk_set)

  def test_ecdsa_key_with_unknown_field_to_public_keyset_handle_success(self):
    jwk_set = """{"keys":[
        {
           "kty":"EC",
           "crv":"P-256",
           "x":"KUPydf4k4cS5EGS82npjEUxKIiBfUGP3wlN49A2GxTY",
           "y":"b22m_Y4sT-jUJSxBVqjrW_DxWyBLopxYHTuFVfx70ZI",
           "alg":"ES256",
           "unknown":1234,
           "use":"sig",
           "key_ops":["verify"]
        }]}"""
    jwt.jwk_set_to_public_keyset_handle(jwk_set)

  def test_ecdsa_key_without_alg_to_public_keyset_handle_fails(self):
    jwk_set = """{"keys":[
        {
           "kty":"EC",
           "crv":"P-256",
           "x":"KUPydf4k4cS5EGS82npjEUxKIiBfUGP3wlN49A2GxTY",
           "y":"b22m_Y4sT-jUJSxBVqjrW_DxWyBLopxYHTuFVfx70ZI",
           "use":"sig",
           "key_ops":["verify"]
        }]}"""
    with self.assertRaises(tink.TinkError):
      jwt.jwk_set_to_public_keyset_handle(jwk_set)

  def test_ecdsa_key_without_kty_to_public_keyset_handle_fails(self):
    jwk_set = """{"keys":[
        {
           "crv":"P-256",
           "x":"KUPydf4k4cS5EGS82npjEUxKIiBfUGP3wlN49A2GxTY",
           "y":"b22m_Y4sT-jUJSxBVqjrW_DxWyBLopxYHTuFVfx70ZI",
           "alg":"ES256",
           "use":"sig",
           "key_ops":["verify"]
        }]}"""
    with self.assertRaises(tink.TinkError):
      jwt.jwk_set_to_public_keyset_handle(jwk_set)

  def test_ecdsa_key_without_crv_to_public_keyset_handle_fails(self):
    jwk_set = """{"keys":[
        {
           "kty":"EC",
           "x":"KUPydf4k4cS5EGS82npjEUxKIiBfUGP3wlN49A2GxTY",
           "y":"b22m_Y4sT-jUJSxBVqjrW_DxWyBLopxYHTuFVfx70ZI",
           "alg":"ES256",
           "use":"sig",
           "key_ops":["verify"]
        }]}"""
    with self.assertRaises(tink.TinkError):
      jwt.jwk_set_to_public_keyset_handle(jwk_set)

  def test_ecdsa_key_with_small_x_primitive_fails(self):
    jwk_set = """{"keys":[
        {
           "kty":"EC",
           "crv":"P-256",
           "x":"AAAwOQ",
           "y":"b22m_Y4sT-jUJSxBVqjrW_DxWyBLopxYHTuFVfx70ZI",
           "alg":"ES256",
           "use":"sig",
           "key_ops":["verify"]
        }]}"""
    handle = jwt.jwk_set_to_public_keyset_handle(jwk_set)
    with self.assertRaises(tink.TinkError):
      handle.primitive(jwt.JwtPublicKeyVerify)

  def test_ecdsa_key_with_small_y_primitive_fails(self):
    jwk_set = """{"keys":[
        {
           "kty":"EC",
           "crv":"P-256",
           "x":"KUPydf4k4cS5EGS82npjEUxKIiBfUGP3wlN49A2GxTY",
           "y":"AAAwOQ",
           "alg":"ES256",
           "use":"sig",
           "key_ops":["verify"]
        }]}"""
    handle = jwt.jwk_set_to_public_keyset_handle(jwk_set)
    with self.assertRaises(tink.TinkError):
      handle.primitive(jwt.JwtPublicKeyVerify)

  def test_ecdsa_key_with_invalid_kty_to_public_keyset_handle_fails(self):
    jwk_set = """{"keys":[
        {
           "kty":"RSA",
           "crv":"P-256",
           "x":"KUPydf4k4cS5EGS82npjEUxKIiBfUGP3wlN49A2GxTY",
           "y":"b22m_Y4sT-jUJSxBVqjrW_DxWyBLopxYHTuFVfx70ZI",
           "alg":"ES256",
           "use":"sig",
           "key_ops":["verify"]
        }]}"""
    with self.assertRaises(tink.TinkError):
      jwt.jwk_set_to_public_keyset_handle(jwk_set)

  def test_ecdsa_key_with_invalid_crv_to_public_keyset_handle_fails(self):
    jwk_set = """{"keys":[
        {
           "kty":"EC",
           "crv":"P-384",
           "x":"KUPydf4k4cS5EGS82npjEUxKIiBfUGP3wlN49A2GxTY",
           "y":"b22m_Y4sT-jUJSxBVqjrW_DxWyBLopxYHTuFVfx70ZI",
           "alg":"ES256",
           "use":"sig",
           "key_ops":["verify"]
        }]}"""
    with self.assertRaises(tink.TinkError):
      jwt.jwk_set_to_public_keyset_handle(jwk_set)

  def test_ecdsa_key_with_invalid_use_to_public_keyset_handle_fails(self):
    jwk_set = """{"keys":[
        {
           "kty":"EC",
           "crv":"P-256",
           "x":"KUPydf4k4cS5EGS82npjEUxKIiBfUGP3wlN49A2GxTY",
           "y":"b22m_Y4sT-jUJSxBVqjrW_DxWyBLopxYHTuFVfx70ZI",
           "alg":"ES256",
           "use":"invalid",
           "key_ops":["verify"]
        }]}"""
    with self.assertRaises(tink.TinkError):
      jwt.jwk_set_to_public_keyset_handle(jwk_set)

  def test_ecdsa_key_with_invalid_key_ops_to_public_keyset_handle_fails(self):
    jwk_set = """{"keys":[
        {
           "kty":"EC",
           "crv":"P-256",
           "x":"KUPydf4k4cS5EGS82npjEUxKIiBfUGP3wlN49A2GxTY",
           "y":"b22m_Y4sT-jUJSxBVqjrW_DxWyBLopxYHTuFVfx70ZI",
           "alg":"ES256",
           "use":"sig",
           "key_ops":["invalid"]
        }]}"""
    with self.assertRaises(tink.TinkError):
      jwt.jwk_set_to_public_keyset_handle(jwk_set)

  def test_ecdsa_key_with_string_key_ops_to_public_keyset_handle_fails(self):
    jwk_set = """{"keys":[
        {
           "kty":"EC",
           "crv":"P-256",
           "x":"KUPydf4k4cS5EGS82npjEUxKIiBfUGP3wlN49A2GxTY",
           "y":"b22m_Y4sT-jUJSxBVqjrW_DxWyBLopxYHTuFVfx70ZI",
           "alg":"ES256",
           "use":"sig",
           "key_ops":"verify"
        }]}"""
    with self.assertRaises(tink.TinkError):
      jwt.jwk_set_to_public_keyset_handle(jwk_set)

  def test_rsa_ssa_pkcs1_without_use_and_key_ops_to_keyset_handle_success(self):
    jwk_set = RS256_JWK_SET.replace(',"use":"sig"',
                                    '').replace(',"key_ops":["verify"]', '')
    keyset_handle = jwt.jwk_set_to_public_keyset_handle(jwk_set)
    output_jwk_set = jwt.jwk_set_from_public_keyset_handle(keyset_handle)
    self.assertEqual(output_jwk_set, RS256_JWK_SET)

  def test_rsa_ssa_pss_without_use_and_key_ops_to_keyset_handle_success(self):
    jwk_set = PS256_JWK_SET.replace(',"use":"sig"',
                                    '').replace(',"key_ops":["verify"]', '')
    keyset_handle = jwt.jwk_set_to_public_keyset_handle(jwk_set)
    output_jwk_set = jwt.jwk_set_from_public_keyset_handle(keyset_handle)
    self.assertEqual(output_jwk_set, PS256_JWK_SET)

  def test_rsa_ssa_pkcs1_with_unknown_property_keyset_handle_success(self):
    jwk_set = RS256_JWK_SET.replace(',"use":"sig"',
                                    ',"use":"sig","unknown":1234')
    keyset_handle = jwt.jwk_set_to_public_keyset_handle(jwk_set)
    output_jwk_set = jwt.jwk_set_from_public_keyset_handle(keyset_handle)
    self.assertEqual(output_jwk_set, RS256_JWK_SET)

  def test_rsa_ssa_pss_with_unknown_property_keyset_handle_success(self):
    jwk_set = PS256_JWK_SET.replace(',"use":"sig"',
                                    ',"use":"sig","unknown":1234')
    keyset_handle = jwt.jwk_set_to_public_keyset_handle(jwk_set)
    output_jwk_set = jwt.jwk_set_from_public_keyset_handle(keyset_handle)
    self.assertEqual(output_jwk_set, PS256_JWK_SET)

  def test_rsa_private_key_to_public_keyset_handle_fails(self):
    # Example from https://datatracker.ietf.org/doc/html/rfc7517#appendix-A.2
    jwk_set = """
     {"keys":
       [
         {"kty":"RSA",
          "n":"0vx7agoebGcQSuuPiLJXZptN9nndrQmbXEps2aiAFbWhM78LhWx4
     cbbfAAtVT86zwu1RK7aPFFxuhDR1L6tSoc_BJECPebWKRXjBZCiFV4n3oknjhMst
     n64tZ_2W-5JsGY4Hc5n9yBXArwl93lqt7_RN5w6Cf0h4QyQ5v-65YGjQR0_FDW2Q
     vzqY368QQMicAtaSqzs8KJZgnYb9c7d0zgdAZHzu6qMQvRL5hajrn1n91CbOpbIS
     D08qNLyrdkt-bFTWhAI4vMQFh6WeZu0fM4lFd2NcRwr3XPksINHaQ-G_xBniIqbw
     0Ls1jF44-csFCur-kEgU8awapJzKnqDKgw",
          "e":"AQAB",
          "d":"X4cTteJY_gn4FYPsXB8rdXix5vwsg1FLN5E3EaG6RJoVH-HLLKD9
     M7dx5oo7GURknchnrRweUkC7hT5fJLM0WbFAKNLWY2vv7B6NqXSzUvxT0_YSfqij
     wp3RTzlBaCxWp4doFk5N2o8Gy_nHNKroADIkJ46pRUohsXywbReAdYaMwFs9tv8d
     _cPVY3i07a3t8MN6TNwm0dSawm9v47UiCl3Sk5ZiG7xojPLu4sbg1U2jx4IBTNBz
     nbJSzFHK66jT8bgkuqsk0GjskDJk19Z4qwjwbsnn4j2WBii3RL-Us2lGVkY8fkFz
     me1z0HbIkfz0Y6mqnOYtqc0X4jfcKoAC8Q",
          "p":"83i-7IvMGXoMXCskv73TKr8637FiO7Z27zv8oj6pbWUQyLPQBQxtPV
     nwD20R-60eTDmD2ujnMt5PoqMrm8RfmNhVWDtjjMmCMjOpSXicFHj7XOuVIYQyqV
     WlWEh6dN36GVZYk93N8Bc9vY41xy8B9RzzOGVQzXvNEvn7O0nVbfs",
          "q":"3dfOR9cuYq-0S-mkFLzgItgMEfFzB2q3hWehMuG0oCuqnb3vobLyum
     qjVZQO1dIrdwgTnCdpYzBcOfW5r370AFXjiWft_NGEiovonizhKpo9VVS78TzFgx
     kIdrecRezsZ-1kYd_s1qDbxtkDEgfAITAG9LUnADun4vIcb6yelxk",
          "dp":"G4sPXkc6Ya9y8oJW9_ILj4xuppu0lzi_H7VTkS8xj5SdX3coE0oim
     YwxIi2emTAue0UOa5dpgFGyBJ4c8tQ2VF402XRugKDTP8akYhFo5tAA77Qe_Nmtu
     YZc3C3m3I24G2GvR5sSDxUyAN2zq8Lfn9EUms6rY3Ob8YeiKkTiBj0",
          "dq":"s9lAH9fggBsoFR8Oac2R_E2gw282rT2kGOAhvIllETE1efrA6huUU
     vMfBcMpn8lqeW6vzznYY5SSQF7pMdC_agI3nG8Ibp1BUb0JUiraRNqUfLhcQb_d9
     GF4Dh7e74WbRsobRonujTYN1xCaP6TO61jvWrX-L18txXw494Q_cgk",
          "qi":"GyM_p6JrXySiz1toFgKbWV-JdI3jQ4ypu9rbMWx3rQJBfmt0FoYzg
     UIZEVFEcOqwemRN81zoDAaa-Bk0KWNGDjJHZDdDmFhW3AN7lI-puxk_mHZGJ11rx
     yR8O55XLSe3SPmRfKwZI6yU24ZxvQKFYItdldUKGzO6Ia6zTKhAVRU",
          "alg":"RS256",
          "kid":"2011-04-29"}
       ]
     }"""
    # remove spaces and line breaks
    jwk_set = jwk_set.replace(' ', '').replace('\n', '')
    # PKCS1
    with self.assertRaises(tink.TinkError):
      jwt.jwk_set_to_public_keyset_handle(jwk_set)
    # PSS
    jwk_set = jwk_set.replace('"alg":"RS256"', '"alg":"PS256"')
    with self.assertRaises(tink.TinkError):
      jwt.jwk_set_to_public_keyset_handle(jwk_set)

  def test_rsa_without_alg_fails(self):
    jwk_set = RS256_JWK_SET.replace(',"alg":"RS256"', '')
    with self.assertRaises(tink.TinkError):
      jwt.jwk_set_to_public_keyset_handle(jwk_set)

  def test_rsa_without_kty_fails(self):
    jwk_set = RS256_JWK_SET.replace('"kty":"RSA",', '')
    # PKCS1
    with self.assertRaises(tink.TinkError):
      jwt.jwk_set_to_public_keyset_handle(jwk_set)
    # PSS
    jwk_set = jwk_set.replace('"alg":"RS256"', '"alg":"PS256"')
    with self.assertRaises(tink.TinkError):
      jwt.jwk_set_to_public_keyset_handle(jwk_set)

  def test_rsa_with_small_n_primitive_fails(self):
    jwk_set = """{"keys":[{
        "kty":"RSA",
        "n":"AAAwOQ",
        "e":"AQAB",
        "use":"sig",
        "alg":"RS256",
        "key_ops":["verify"]}]}"""
    # PKCS1
    handle = jwt.jwk_set_to_public_keyset_handle(jwk_set)
    with self.assertRaises(tink.TinkError):
      handle.primitive(jwt.JwtPublicKeyVerify)
    # test PSS
    jwk_set = jwk_set.replace('"alg":"RS256"', '"alg":"PS256"')
    handle = jwt.jwk_set_to_public_keyset_handle(jwk_set)
    with self.assertRaises(tink.TinkError):
      handle.primitive(jwt.JwtPublicKeyVerify)

  def test_rsa_with_invalid_kty_fails(self):
    jwk_set = RS256_JWK_SET.replace('"kty":"RSA"', '"kty":"EC"')
    # PKCS1
    with self.assertRaises(tink.TinkError):
      jwt.jwk_set_to_public_keyset_handle(jwk_set)
    # PSS
    jwk_set = jwk_set.replace('"alg":"RS256"', '"alg":"PS256"')
    with self.assertRaises(tink.TinkError):
      jwt.jwk_set_to_public_keyset_handle(jwk_set)

  def test_rsa_with_invalid_use_fails(self):
    jwk_set = RS256_JWK_SET.replace('"use":"sig"', '"use":"invalid"')
    # PKCS1
    with self.assertRaises(tink.TinkError):
      jwt.jwk_set_to_public_keyset_handle(jwk_set)
    # PSS
    jwk_set = jwk_set.replace('"alg":"RS256"', '"alg":"PS256"')
    with self.assertRaises(tink.TinkError):
      jwt.jwk_set_to_public_keyset_handle(jwk_set)

  def test_rsa_with_invalid_key_ops_fails(self):
    jwk_set = RS256_JWK_SET.replace('"key_ops":["verify"]',
                                    '"key_ops":["invalid"]')
    # PKCS1
    with self.assertRaises(tink.TinkError):
      jwt.jwk_set_to_public_keyset_handle(jwk_set)
    # PSS
    jwk_set = jwk_set.replace('"alg":"RS256"', '"alg":"PS256"')
    with self.assertRaises(tink.TinkError):
      jwt.jwk_set_to_public_keyset_handle(jwk_set)

  def test_rsa_with_string_key_ops_fails(self):
    jwk_set = RS256_JWK_SET.replace('"key_ops":["verify"]',
                                    '"key_ops":"verify"')
    # PKCS1
    with self.assertRaises(tink.TinkError):
      jwt.jwk_set_to_public_keyset_handle(jwk_set)
    # PSS
    jwk_set = jwk_set.replace('"alg":"RS256"', '"alg":"PS256"')
    with self.assertRaises(tink.TinkError):
      jwt.jwk_set_to_public_keyset_handle(jwk_set)

  def test_ml_dsa_without_use_and_key_ops_to_keyset_handle_success(self):
    # Remove the "use" and "key_ops" properties from the JWK set.
    parsed_jwk_set = json.loads(MLDSA44_JWK_SET)
    del parsed_jwk_set['keys'][0]['use']
    del parsed_jwk_set['keys'][0]['key_ops']
    jwk_set = json.dumps(parsed_jwk_set)

    keyset_handle = jwt.jwk_set_to_public_keyset_handle(jwk_set)
    output_jwk_set = jwt.jwk_set_from_public_keyset_handle(keyset_handle)
    self.assertEqual(output_jwk_set, MLDSA44_JWK_SET)

  def test_ml_dsa_with_unknown_property_keyset_handle_success(self):
    # Add an unknown property to the JWK set.
    parsed_jwk_set = json.loads(MLDSA44_JWK_SET)
    parsed_jwk_set['keys'][0]['unknown'] = 1234
    jwk_set = json.dumps(parsed_jwk_set)

    keyset_handle = jwt.jwk_set_to_public_keyset_handle(jwk_set)
    output_jwk_set = jwt.jwk_set_from_public_keyset_handle(keyset_handle)
    self.assertEqual(output_jwk_set, MLDSA44_JWK_SET)

  def test_mldsa_private_key_to_public_keyset_handle_fails(self):
    # Example from https://datatracker.ietf.org/doc/html/rfc9964#appendix-A.1
    jwk_set = (
        '{"keys":[{'
        '"kid":"T4xl70S7MT6Zeq6r9V9fPJGVn76wfnXJ21-gyo0Gu6o",'
        '"kty":"AKP",'
        '"alg":"ML-DSA-44",'
        '"pub":"unH59k4RuutY-pxvu24U5h8YZD2rSVtHU5qRZsoBmBMcRPgmu9VuNOVdteXi'
        '1zNIXjnqJg_GAAxepLqA00Vc3lO0bzRIKu39VFD8Lhuk8l0V-cFEJC-zm7UihxiQMMUEmOFx'
        'e3x1ixkKZ0jqmqP3rKryx8tSbtcXyfea64QhT6XNje2SoMP6FViBDxLHBQo2dwjRls0k5a-X'
        'SQSu2OTOiHLoaWsLe8pQ5FLNfTDqmkrawDEdZyxr3oSWJAsHQxRjcIiVzZuvwxYy1zl2STiP'
        '2vy_fTBaPemkleynQzqPg7oPCyXEE8bjnJbrfWkbNNN8438e6tHPIX4l7zTuzz98YPhLjt_d'
        '6EBdT4MldsYe-Y4KLyjaGHcAlTkk9oa5RhRwW89T0z_t1DSO3dvfKLUGXh8gd1BD6Fz5Mfgp'
        'F5NjoafnQEqDjsAAhrCXY4b-Y3yYJEdX4_dp3dRGdHG_rWcPmgX4JG7lCnser4f8QGnDriqi'
        'AzJYEXeS8LzUngg_0bx0lqv_KcyU5IaLISFO0xZSU5mmEPvdSoDnyAcV8pV44qhLtAvd29n0'
        'ehG259oRihtljTWeiu9V60a1N2tbZVl5mEqSK-6_xZvNYA1TCdzNctvweH24unV7U3wer9XA'
        '9Q6kvJWDVJ4oKaQsKMrCSMlteBJMRxWbGK7ddUq6F7GdQw-3j2M-qdJvVKm9UPjY9rc1lPgo'
        'l25-oJxTu7nxGlbJUH-4m5pevAN6NyZ6lfhbjWTKlxkrEKZvQXs_Yf6cpXEwpI_ZJeriq1UC'
        '1XHIpRkDwdOY9MH3an4RdDl2r9vGl_IwlKPNdh_5aF3jLgn7PCit1FNJAwC8fIncAXgAlgcX'
        'IpRXdfJk4bBiO89GGccSyDh2EgXYdpG3XvNgGWy7npuSoNTE7WIyblAk13UQuO4sdCbMIuri'
        'CdyfE73mvwj15xgb07RZRQtFGlFTmnFcIdZ90zDrWXDbANntv7KCKwNvoTuv64bY3HiGbj-N'
        'Q-U9eMylWVpvr4hrXcES8c9K3PqHWADZC0iIOvlzFv4VBoc_wVflcOrL_SIoaNFCNBAZZq-2'
        'v5lAgpJTqVOtqJ_HVraoSfcKy5g45p-qULunXj6Jwq21fobQiKubBKKOZwcJFyJD7F4ACKXO'
        'rz-HIvSHMCWW_9dVrRuCpJw0s0aVFbRqopDNhu446nqb4_EDYQM1tTHMozPd_jKxRRD0sH75'
        'X8ZoToxFSpLBDbtdWcenxj-zBf6IGWfZnmaetjKEBYJWC7QDQx1A91pJVJCEgieCkoIfTqke'
        'QuePpIyu48g2FG3P1zjRF-kumhUTfSjo5qS0YiZQy0E1BMs6M11EvuxXRsHClLHoy5nLYI2S'
        'j4zjVjYyxSHyPRPGGo9hwB34yWxzYNtPPGiqXS_dNCpi_zRZwRY4lCGrQ-hYTEWIK1Dm5Olt'
        'tvC4_eiQ1dv63NiGkLRJ5kJA3bICN0fzCDY-MBqnd1cWn8YVBijVkgtaoascjL9EywDgJdeH'
        'nXK0eeOvUxHHhXJVkNqcibn8O4RQdpVU60TSA-uiu675ytIjcBHC6kTv8A8pmkj_4oypPd-F'
        '92YIJC741swkYQoeIHj8rE-ThcMUkF7KqC5VORbZTRp8HsZSqgiJcIPaouuxd1-8Rxrid3fX'
        'kE6p8bkrysPYoxWEJgh7ZFsRCPDWX-yTeJwFN0PKFP1j0F6YtlLfK5wv-c4F8ZQHA_-yc_gO'
        'Dicy7KmWDZgbTP07e7gEWzw4MFRrndjbDQ",'
        '"priv":"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"'
        '}]}'
    )
    with self.assertRaisesRegex(
        tink.TinkError, 'importing ML DSA private keys is not implemented'
    ):
      jwt.jwk_set_to_public_keyset_handle(jwk_set)

  def test_ml_dsa_without_alg_fails(self):
    # Remove the "alg" property from the JWK set.
    parsed_jwk_set = json.loads(MLDSA44_JWK_SET)
    del parsed_jwk_set['keys'][0]['alg']
    jwk_set = json.dumps(parsed_jwk_set)

    with self.assertRaisesRegex(tink.TinkError, 'invalid JWK:.*'):
      jwt.jwk_set_to_public_keyset_handle(jwk_set)

  def test_ml_dsa_without_kty_fails(self):
    # Remove the "kty" property from the JWK set.
    parsed_jwk_set = json.loads(MLDSA44_JWK_SET)
    del parsed_jwk_set['keys'][0]['kty']
    jwk_set = json.dumps(parsed_jwk_set)

    with self.assertRaisesRegex(tink.TinkError, 'invalid kty'):
      jwt.jwk_set_to_public_keyset_handle(jwk_set)

  def test_ml_dsa_with_small_pub_value_fails(self):
    jwk_set = (
        '{"keys":[{'
        '"kid":"T4xl70S7MT6Zeq6r9V9fPJGVn76wfnXJ21-gyo0Gu6o",'
        '"kty":"AKP",'
        '"alg":"ML-DSA-44",'
        '"pub":"DAdMM4zGMHdkzufqItc-4x6QZNMO3QtN2wGPNzkuSyE"'
        '}]}'
    )
    handle = jwt.jwk_set_to_public_keyset_handle(jwk_set)
    with self.assertRaisesRegex(
        tink.TinkError, 'Invalid JWT ML-DSA public key size.*'
    ):
      handle.primitive(jwt.JwtPublicKeyVerify)

  def test_ml_dsa_with_invalid_kty_fails(self):
    # Change the "kty" property to "RSA".
    parsed_jwk_set = json.loads(MLDSA44_JWK_SET)
    parsed_jwk_set['keys'][0]['kty'] = 'RSA'
    jwk_set = json.dumps(parsed_jwk_set)

    with self.assertRaisesRegex(tink.TinkError, 'invalid kty'):
      jwt.jwk_set_to_public_keyset_handle(jwk_set)

  def test_ml_dsa_with_invalid_use_fails(self):
    # Change the "use" property to "invalid".
    parsed_jwk_set = json.loads(MLDSA44_JWK_SET)
    parsed_jwk_set['keys'][0]['use'] = 'invalid'
    jwk_set = json.dumps(parsed_jwk_set)

    with self.assertRaisesRegex(tink.TinkError, 'invalid use'):
      jwt.jwk_set_to_public_keyset_handle(jwk_set)

  def test_ml_dsa_with_invalid_key_ops_fails(self):
    # Change the "key_ops" property to "invalid".
    parsed_jwk_set = json.loads(MLDSA44_JWK_SET)
    parsed_jwk_set['keys'][0]['key_ops'] = ['invalid']
    jwk_set = json.dumps(parsed_jwk_set)

    with self.assertRaisesRegex(tink.TinkError, 'invalid key_ops'):
      jwt.jwk_set_to_public_keyset_handle(jwk_set)

  def test_jwk_set_to_public_keyset_handle_with_invalid_json_raises_tink_error(
      self):
    with self.assertRaises(tink.TinkError):
      jwt.jwk_set_to_public_keyset_handle('invalid')

  @parameterized.parameters(
      # Duplicate "alg" — Python stdlib json silently picks second occurrence
      # (last-wins); sibling Tink ports (tink-cc/tink-go/tink-java) reject
      # via protobuf JSON parser. This brings tink-py to documented parity.
      ('{"keys":[{"alg":"none","alg":"PS256","kty":"RSA",'
       '"n":"AAAA","e":"AAAA"}]}',),
      # Duplicate "kid"
      ('{"keys":[{"alg":"PS256","kty":"RSA","n":"AAAA","e":"AAAA",'
       '"kid":"victim_kid","kid":"attacker_kid"}]}',),
      # Duplicate "kty" (first "EC", second "RSA")
      ('{"keys":[{"alg":"PS256","kty":"EC","kty":"RSA",'
       '"n":"AAAA","e":"AAAA"}]}',),
      # Duplicate "n"
      ('{"keys":[{"alg":"PS256","kty":"RSA","n":"AA","n":"AAAA",'
       '"e":"AAAA"}]}',),
      # Duplicate "keys" at top level
      ('{"keys":[],"keys":[]}',),
  )
  def test_jwk_set_with_duplicate_json_keys_raises_tink_error(self, jwk_set):
    with self.assertRaises(tink.TinkError):
      jwt.jwk_set_to_public_keyset_handle(jwk_set)

  @parameterized.parameters(
      # Non-string "alg" — without _get_required_str, alg.startswith()
      # raises AttributeError; documented exception is tink.TinkError only.
      ('{"keys":[{"alg":null,"kty":"RSA","n":"AQAB","e":"AQAB"}]}',),
      ('{"keys":[{"alg":{},"kty":"RSA","n":"AQAB","e":"AQAB"}]}',),
      ('{"keys":[{"alg":42,"kty":"RSA","n":"AQAB","e":"AQAB"}]}',),
      ('{"keys":[{"alg":[],"kty":"RSA","n":"AQAB","e":"AQAB"}]}',),
      # Non-string "n" / "e" — _base64_decode would raise on .encode().
      ('{"keys":[{"alg":"RS256","kty":"RSA","n":null,"e":"AQAB"}]}',),
      ('{"keys":[{"alg":"RS256","kty":"RSA","n":42,"e":"AQAB"}]}',),
      ('{"keys":[{"alg":"RS256","kty":"RSA","n":"AQAB","e":null}]}',),
      ('{"keys":[{"alg":"PS256","kty":"RSA","n":"AQAB","e":{}}]}',),
      # Non-string "x" / "y" on ECDSA path.
      ('{"keys":[{"alg":"ES256","kty":"EC","crv":"P-256",'
       '"x":null,"y":"AQAB"}]}',),
      ('{"keys":[{"alg":"ES256","kty":"EC","crv":"P-256",'
       '"x":"AQAB","y":42}]}',),
      # Non-string "kid" on each algorithm family.
      ('{"keys":[{"alg":"RS256","kty":"RSA","n":"AQAB","e":"AQAB",'
       '"kid":42}]}',),
      ('{"keys":[{"alg":"PS256","kty":"RSA","n":"AQAB","e":"AQAB",'
       '"kid":{}}]}',),
      ('{"keys":[{"alg":"ES256","kty":"EC","crv":"P-256",'
       '"x":"AQAB","y":"AQAB","kid":[]}]}',),
  )
  def test_jwk_set_with_non_string_field_raises_tink_error(self, jwk_set):
    with self.assertRaises(tink.TinkError):
      jwt.jwk_set_to_public_keyset_handle(jwk_set)

  @parameterized.parameters(
      # "keys" must be a list; non-list types previously raised a TypeError
      # from "for key in keys_dict['keys']" (on dict it iterates keys, on
      # int/None it raises TypeError leaking the type into the stack trace).
      ('{"keys":"not-a-list"}',),
      ('{"keys":42}',),
      ('{"keys":null}',),
      ('{"keys":{"a":"b"}}',),
  )
  def test_jwk_set_with_non_list_keys_field_raises_tink_error(self, jwk_set):
    with self.assertRaises(tink.TinkError):
      jwt.jwk_set_to_public_keyset_handle(jwk_set)

  @parameterized.parameters(
      # Each entry of "keys" must be a JSON object; non-objects previously
      # leaked TypeError from the alg lookup.
      ('{"keys":["not-a-key"]}',),
      ('{"keys":[null]}',),
      ('{"keys":[42]}',),
      ('{"keys":[[]]}',),
  )
  def test_jwk_set_with_non_object_key_entry_raises_tink_error(self, jwk_set):
    with self.assertRaises(tink.TinkError):
      jwt.jwk_set_to_public_keyset_handle(jwk_set)

  @parameterized.parameters(
      ('123',),
      ('null',),
      ('1.5',),
      ('true',),
      ('[]',),
      ('"prefix keys suffix"',),
  )
  def test_jwk_set_with_non_dict_json_raises_tink_error(self, jwk_set):
    with self.assertRaises(tink.TinkError):
      jwt.jwk_set_to_public_keyset_handle(jwk_set)

  @parameterized.parameters(
      # Not JSON, even in a member that the converter does not use.
      ('"unused":NaN',),
      ('"unused":Infinity',),
      ('"unused":-Infinity',),
      # Unpaired surrogates.
      ('"unused":"\\ud834"',),
      ('"kid":"\\ud834"',),
  )
  def test_jwk_set_with_invalid_json_value_raises_tink_error(self, member):
    # The same key without the extra member is accepted.
    _ = jwt.jwk_set_to_public_keyset_handle(ES256_JWK_SET)
    jwk_set = ES256_JWK_SET.replace('{"keys":[{', '{"keys":[{%s,' % member)
    with self.assertRaises(tink.TinkError):
      jwt.jwk_set_to_public_keyset_handle(jwk_set)

  def test_jwk_set_with_deeply_nested_json_raises_tink_error(self):
    jwk_set = '{"keys":' + '{"a":' * 10000 + '}' * 10000 + '}'
    with self.assertRaises(tink.TinkError):
      jwt.jwk_set_to_public_keyset_handle(jwk_set)

  @parameterized.parameters(
      ('{"keys":[{"alg":"ES256","kty":"EC","crv":"P-256","key_ops":123}]}',),
      ('{"keys":[{"alg":"ES256","kty":"EC","crv":"P-256","key_ops":null}]}',),
      ('{"keys":[{"alg":"ES256","kty":"EC","crv":"P-256",'
       '"key_ops":{"0":"verify"}}]}',),
      ('{"keys":[{"alg":"RS256","kty":"RSA","key_ops":123}]}',),
      ('{"keys":[{"alg":"PS256","kty":"RSA","key_ops":{"0":"verify"}}]}',),
  )
  def test_jwk_set_with_non_list_key_ops_raises_tink_error(self, jwk_set):
    with self.assertRaises(tink.TinkError):
      jwt.jwk_set_to_public_keyset_handle(jwk_set)


if __name__ == '__main__':
  absltest.main()
