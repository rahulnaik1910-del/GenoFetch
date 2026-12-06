import io


from collections import defaultdict





import matplotlib


matplotlib.use("Agg")





import matplotlib.pyplot as plt


from matplotlib.patches import Patch, Rectangle


from matplotlib.ticker import StrMethodFormatter





# GenoFetch v2.0 - Partial Transcript Detection





COLORS = {


    "exon": "#93c5fd",


    "CDS": "#2563eb",


    "five_prime_UTR": "#f59e0b",


    "three_prime_UTR": "#ea580c",


}








def make_gene_structure(


    chromosome,


    region_start,


    region_end,


    annotations,


    output_format="png"


):


    """


    Generate a transcript-specific gene structure PNG.





    Coordinates are 1-based inclusive.


    Returns PNG bytes or None.


    """





    region_start = int(region_start)


    region_end = int(region_end)





    if region_start < 1 or region_end < region_start:


        raise ValueError("Invalid genomic coordinates")





    transcripts = {}





    # Identify transcripts


    for row in annotations:


        if str(row.get("chromosome")) != str(chromosome):


            continue





        if row.get("feature_type") not in ("mRNA", "transcript"):


            continue





        transcript_id = row.get("feature_id", "")





        if not transcript_id:


            continue





        transcripts[transcript_id] = {


            "id": transcript_id,


            "gene_id": row.get("parent", ""),


            "start": int(row["feature_start"]),


            "end": int(row["feature_end"]),


            "strand": row.get("strand", "."),


            "features": defaultdict(list),


        }





    if not transcripts:


        return None





    # Attach child features


    for row in annotations:


        if str(row.get("chromosome")) != str(chromosome):


            continue





        feature_type = row.get("feature_type")





        if feature_type not in COLORS:


            continue





        parents = str(row.get("parent", "")).split(",")





        for parent in parents:


            parent = parent.strip()





            if parent in transcripts:


                transcripts[parent]["features"][


                    feature_type


                ].append((


                    int(row["feature_start"]),


                    int(row["feature_end"])


                ))





    ordered = sorted(


        transcripts.values(),


        key=lambda t: (t["start"], t["id"])


    )




    # GF-VIS-001: Exclude non-overlapping transcripts

    # before allocating or exporting a figure.

    ordered = [

        transcript for transcript in ordered

        if transcript["start"] <= region_end

        and transcript["end"] >= region_start

        and transcript["start"] <= transcript["end"]

    ]



    if not ordered:

        return None






    fig_height = max(4, len(ordered) * 1.1 + 1.8)


    fig, ax = plt.subplots(figsize=(13, fig_height))





    # GENOFETCH_V15_LAYOUT_UPDATED


    # Reserve a separate area for transcript labels


    fig.subplots_adjust(left=0.30, right=0.80)





    label_transform = ax.get_yaxis_transform()








    def draw_block(start, end, y, color):


        left = max(start, region_start)


        right = min(end, region_end)





        if left > right:


            return





        ax.add_patch(


            Rectangle(


                (left, y - 0.17),


                right - left + 1,


                0.34,


                facecolor=color,


                edgecolor="white",


                linewidth=0.4,


                zorder=3


            )


        )





    for index, transcript in enumerate(ordered):





        y = len(ordered) - index





        left = max(transcript["start"], region_start)


        right = min(transcript["end"], region_end)





        if left > right:


            continue





        # NEW: Detect partial transcript boundaries


        clipped_left = transcript["start"] < region_start


        clipped_right = transcript["end"] > region_end





        if clipped_left and clipped_right:


            status = "PARTIAL (both ends)"


        elif clipped_left:


            status = "PARTIAL (left)"


        elif clipped_right:


            status = "PARTIAL (right)"


        else:


            status = "COMPLETE"





        # Transcript backbone


        ax.plot(


            [left, right],


            [y, y],


            color="#64748b",


            linewidth=2,


            zorder=1


        )





        # Draw exons, CDS and UTRs


        for feature_type in COLORS:


            for start, end in transcript["features"][


                feature_type


            ]:


                draw_block(


                    start, end, y,


                    COLORS[feature_type]


                )





        strand = transcript["strand"]





        # Transcription direction


        # GF-VIS-002: Suppress zero-length arrows.
        if strand in ("+", "-") and right > left:


            arrow_length = min(


                100, max(1, (right - left) // 5)


            )





            if strand == "+":


                arrow_start = max(


                    left, right - arrow_length


                )


                arrow_dx = right - arrow_start


            else:


                arrow_start = min(


                    right, left + arrow_length


                )


                arrow_dx = left - arrow_start





            ax.annotate(


                "",


                xy=(arrow_start + arrow_dx, y - 0.30),


                xytext=(arrow_start, y - 0.30),


                arrowprops={


                    "arrowstyle": "->",


                    "color": "#475569",


                    "lw": 1.2


                }


            )





        gene_name = transcript["gene_id"].replace(


            "gene:", ""


        )





        transcript_name = transcript["id"].replace(


            "transcript:", ""


        )





        # NEW: Transcript status label


        # GENOFETCH_V15_TWO_LINE_LABELS


        label = (


            f"{transcript_name} ({strand})"


            + "\n"


            + status


        )





        ax.text(


            -0.03,


            y,


            label,


            transform=label_transform,


            fontsize=10,


            linespacing=1.5,


            ha="right",


            va="center",


            clip_on=False,


            color=(


                "#b45309"


                if status.startswith("PARTIAL")


                else "#166534"


            )


        )





        # NEW: Boundary markers


        if clipped_left:


            ax.plot(


                left, y,


                marker="<",


                color="#dc2626",


                markersize=8,


                zorder=5


            )





        if clipped_right:


            ax.plot(


                right, y,


                marker=">",


                color="#dc2626",


                markersize=8,


                zorder=5


            )





    ax.set_xlim(region_start, region_end + 1)


    ax.set_ylim(0.3, len(ordered) + 0.9)





    ax.set_yticks([])


    ax.set_xlabel("Genomic coordinate (bp)")


    ax.xaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))





    ax.set_title(


        f"GenoFetch v2.0 | Transcript Structure\n"


        f"Chromosome {chromosome}: "


        f"{region_start:,}-{region_end:,}"


    )





    ax.grid(axis="x", alpha=0.2)





    legend = [


        Patch(facecolor=color, label=feature)


        for feature, color in COLORS.items()


    ]





    legend.append(


        Patch(


            facecolor="#dc2626",


            label="Red marker = clipped boundary"


        )


    )





    ax.legend(


        handles=legend,


        loc="upper left",


        bbox_to_anchor=(1.01, 1)


    )





    # Layout spacing controlled by subplots_adjust





    image_buffer = io.BytesIO()





    # GENOFETCH_V15_SVG_EXPORT


    output_format = output_format.lower()





    if output_format not in ("png", "svg"):


        plt.close(fig)


        raise ValueError("Output format must be png or svg")





    fig.savefig(


        image_buffer,


        format=output_format,


        dpi=200,


        bbox_inches="tight"


    )





    plt.close(fig)





    return image_buffer.getvalue()
