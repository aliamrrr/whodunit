import re

TRANSLATIONS = [
    (r"^Nothing unusual: ", r""),
    (r"^Problem found: ", r""),
    (r"^(\d+) of (\d+) bytes are really correct$", r"\1 octets sur \2 sont vraiment corrects."),
    (r"^every register access follows the datasheet$", r"Chaque accès aux registres suit la datasheet."),
    (r"^chip and datasheet agree on the basics$", r"La puce fait bien ce que dit la datasheet."),
    (r"^simplest case passes$", r"Le cas le plus simple passe."),
    (r"^simplest case also fails \((\w+)\)$", r"Même le cas le plus simple échoue."),
    (r"^still fails when slowed down$", r"Le test échoue encore au ralenti."),
    (r"^passes when register writes are spaced out$", r"Le test passe quand on espace les écritures."),
    (r"^LEN register asked for (\d+) bytes, chip moved (\d+)$", r"On a demandé \1 octets, la puce en a déplacé \2."),
    (r"^asked for (\d+) bytes, chip moved (\d+)$", r"On a demandé \1 octets, la puce en a déplacé \2."),
    (r"^(\d+) of (\d+) other inputs fail$", r"\1 essais sur \2 échouent."),
    (r"^checker accepts a perfect answer$", r"Le test accepte une réponse parfaite."),
    (r"^checker rejects a perfect answer$", r"Le test refuse une réponse pourtant parfaite."),
    (r"^a bit lasts (\d+) clocks, documented (\d+)$", r"Un bit dure \1 cycles, la datasheet en annonce \2."),
    (r"^(\d+) bytes written, (\d+) frames sent$", r"\1 octets écrits, \2 trames envoyées."),
    (r"^switched off before TX_EMPTY$", r"Le firmware coupe l'UART avant TX_EMPTY."),
    (r"^command bytes are in the wrong order$", r"Les octets de la commande sont dans le mauvais ordre."),
    (r"^(\w+) not seen where documented$", r"\1 n'est pas là où la datasheet l'annonce."),
    (r"^(\d+) transfers, (\d+) bits sampled$", r"\1 transferts, \2 bits lus."),
    (r"^chip select toggles during the command$", r"Le signal de sélection bouge pendant la commande."),
    (r"^(\w+) = (\d+), datasheet asks for (\d+)$", r"\1 vaut \2, la datasheet demande \3."),
    (r"^copy was used before completion was seen$", r"La copie est lue avant d'être terminée."),
    (r"^(\d+) reads of RXDATA before BUSY cleared$", r"\1 lectures de RXDATA avant la fin de BUSY."),
    (r"^DONE does not clear as documented$", r"DONE ne s'efface pas comme l'annonce la datasheet."),
    (r"^parity is not as documented$", r"La parité ne correspond pas à la datasheet."),
    (r"^DONE was not cleared before START$", r"DONE n'est pas effacé avant START."),
    (r"^(\d+) writes without checking TX_FULL$", r"\1 écritures sans vérifier TX_FULL."),
    (r"^(\d+) clock pulses for one byte$", r"\1 coups d'horloge pour un octet."),
    (r"The test passes\.", r"Le test passe."),
    (r"The test fails at byte index (\d+)\.", r"Le test échoue à l'octet \1."),
    (r"The test gives up waiting\.", r"Le test abandonne l'attente."),
    (r"The program never finishes\.", r"Le programme ne se termine jamais."),
    (r"(\d+) of (\d+) bytes really arrived correctly\.", r"\1 octets sur \2 sont bien arrivés."),
    (
        r" An independent check finds that the peripheral did not deliver the right data\.",
        " Un contrôle indépendant montre que le périphérique n'a pas livré les bonnes données.",
    ),
    (r" The test no longer notices when one byte is wrong\.", " Mais le test ne remarque plus un octet faux."),
    (r"Failing test: passes\.", r"Le test en échec passe."),
    (r"Failing test: still fails\.", r"Le test échoue toujours."),
    (r"Other inputs: (\d+) of (\d+) pass\.", r"Autres essais : \1 sur \2 passent."),
    (r"^Error: the firmware does not compile[\s\S]*", r"Le firmware ne compile pas."),
    (r"^Error: ([\s\S]*)", r"Refusé : \1"),
]
COMPILED = [(re.compile(pattern), replacement) for pattern, replacement in TRANSLATIONS]


def to_french(text: str) -> str:
    for pattern, replacement in COMPILED:
        text = pattern.sub(replacement, text)
    return text
